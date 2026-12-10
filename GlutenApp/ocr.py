"""Локальное распознавание текста с JPG и PNG."""
import os
import re
import sys
from io import BytesIO
from math import log2
from pathlib import Path
from time import monotonic

from PIL import Image, ImageChops, ImageFilter, ImageOps, UnidentifiedImageError
from tesserocr import PSM, PyTessBaseAPI

MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_PHOTO_PIXELS = 24_000_000
MAX_OCR_SIDE = 3200
MIN_OCR_SIDE = 1600
OCR_TIMEOUT_SECONDS = 10
MIN_CONFIDENCE = 45
RETRY_CONFIDENCE = 80
TESSDATA_DIR = Path(
    getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)
) / 'tessdata'

_COMPOSITION_HEADER = re.compile(r'(?im)^[ \t]*(?:состав|ingredients)[ \t]*[:：]')
_FOOTER_HEADER = re.compile(
    r'(?im)^[ \t]*(?:пищевая ценность|энергетическая ценность|условия хранения|'
    r'nutrition facts|nutritional? (?:information|value)|storage instructions)\b'
)
_ALLERGEN_WARNING = re.compile(
    r'(?i)\b(?:может\s+содержать|следы|содержит|аллерген\w*|'
    r'may\s+contain|contains|traces\s+of|allergens?)\b'
)
_WORDS = re.compile(r'[^\W\d_]{2,}')


class PhotoError(Exception):
    """Фото или результат распознавания нельзя обработать."""


def _deskew(image: Image.Image) -> Image.Image:
    """Выравнивает строки по максимуму контраста между соседними рядами."""
    preview = image.copy()
    preview.thumbnail((720, 720))
    # Убираем слабые тени с уменьшенной копии, сохраняя штрихи букв.
    background = preview.filter(ImageFilter.GaussianBlur(radius=8))
    ink = ImageChops.subtract(background, preview).point(lambda value: 255 if value > 22 else 0)

    def row_score(angle):
        rotated = ink.rotate(angle, expand=True)
        rows = rotated.resize((1, rotated.height), Image.Resampling.BOX).tobytes()
        return sum((a - b) ** 2 for a, b in zip(rows, rows[1:])) * rotated.width ** 2

    angle = max(range(-16, 17, 4), key=row_score)
    angle = max(range(angle - 2, angle + 3), key=row_score)
    if abs(angle) < 2 or row_score(angle) <= row_score(0) * 1.2:
        return image
    return image.rotate(angle, Image.Resampling.BICUBIC, expand=True, fillcolor=255)


def _prepare_image(image: Image.Image) -> Image.Image:
    width, height = image.size
    scale = min(3, MIN_OCR_SIDE / max(width, height))
    if scale > 1:
        image = image.resize((round(width * scale), round(height * scale)), Image.Resampling.LANCZOS)
    return ImageOps.autocontrast(image, cutoff=0.5)


def _clean_ocr_text(raw_text: str) -> str:
    """Убирает лишние разделы этикетки, сохраняя сами слова и знаки."""
    cleaned = re.sub(r'\u00ad(?:[ \t]*\n\s*)?', '', raw_text).strip()
    header = _COMPOSITION_HEADER.search(cleaned)
    if header and not _ALLERGEN_WARNING.search(cleaned[:header.start()]):
        cleaned = cleaned[header.start():]
    footer = _FOOTER_HEADER.search(cleaned)
    if footer and not _ALLERGEN_WARNING.search(cleaned[footer.start():]):
        cleaned = cleaned[:footer.start()]
    return '\n'.join(line.strip() for line in cleaned.splitlines() if line.strip())


def _recognize(engine, image):
    deadline = monotonic() + OCR_TIMEOUT_SECONDS
    best_text, best_score, best_confidence = '', 0, 0

    def try_image(variant, mode, threshold=0):
        nonlocal best_text, best_score, best_confidence
        timeout = int((deadline - monotonic()) * 1000)
        if timeout <= 0:
            return
        engine.SetPageSegMode(mode)
        engine.SetVariable('thresholding_method', str(threshold))
        engine.SetImage(ImageOps.expand(variant, border=14, fill=255))
        engine.SetSourceResolution(300)
        if not engine.Recognize(timeout=timeout):
            return
        text = _clean_ocr_text(engine.GetUTF8Text())
        words = _WORDS.findall(text)
        confidence = engine.MeanTextConf()
        if not words or confidence < MIN_CONFIDENCE:
            return
        # Полнота учитывается с умеренным весом, чтобы не выигрывал длинный мусор.
        score = confidence + 4 * log2(1 + len(words))
        score += 5 * bool(_COMPOSITION_HEADER.search(text))
        score += 4 * bool(_ALLERGEN_WARNING.search(text))
        if score > best_score:
            best_text, best_score, best_confidence = text, score, confidence

    # У тёмных этикеток сначала меняем полярность, чтобы фон стал светлым.
    histogram = image.histogram()
    if sum(histogram[:128]) > sum(histogram[128:]):
        image = ImageOps.invert(image)
    upright = _deskew(image)
    try_image(upright, PSM.AUTO)
    try_image(upright, PSM.SINGLE_BLOCK)
    if best_confidence < RETRY_CONFIDENCE:
        try_image(upright, PSM.AUTO, threshold=2)  # Локальный порог Sauvola для теней и бликов.
        try_image(upright, PSM.SPARSE_TEXT)
        try_image(ImageOps.invert(image), PSM.SINGLE_BLOCK)
        if upright is not image:
            try_image(image, PSM.SINGLE_BLOCK)
    if best_confidence < RETRY_CONFIDENCE:
        for rotation in (Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_270, Image.Transpose.ROTATE_180):
            if monotonic() >= deadline:
                break
            rotated = _deskew(image.transpose(rotation))
            try_image(rotated, PSM.SINGLE_BLOCK)
            try_image(rotated, PSM.AUTO)
            if best_confidence >= RETRY_CONFIDENCE:
                break
    return best_text


def recognize_photo(file):
    data = file.read(MAX_PHOTO_BYTES + 1)
    if not data:
        raise PhotoError('Выберите файл JPG или PNG.')
    if len(data) > MAX_PHOTO_BYTES:
        raise PhotoError('Размер фотографии должен быть не больше 5 МБ.')

    try:
        with Image.open(BytesIO(data), formats=('JPEG', 'PNG')) as source:
            if source.width * source.height > MAX_PHOTO_PIXELS:
                raise PhotoError('Фото слишком большого разрешения. Обрежьте его до области состава.')
            oriented = ImageOps.exif_transpose(source)
            oriented.thumbnail((MAX_OCR_SIDE, MAX_OCR_SIDE), Image.Resampling.LANCZOS)
            rgba = oriented.convert('RGBA')
            gray = Image.new('L', rgba.size, 255)
            gray.paste(rgba.convert('L'), mask=rgba.getchannel('A'))
            image = _prepare_image(gray)
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise PhotoError('Не удалось прочитать изображение. Выберите исправный файл JPG или PNG.') from error

    if not all((TESSDATA_DIR / f'{language}.traineddata').is_file() for language in ('rus', 'eng')):
        raise PhotoError('Языковые файлы OCR отсутствуют. Пока можно ввести состав вручную.')

    try:
        model_path = os.path.relpath(TESSDATA_DIR) if os.name == 'nt' else str(TESSDATA_DIR)
        with PyTessBaseAPI(path=model_path, lang='rus+eng') as engine:
            text = _recognize(engine, image)
    except (RuntimeError, ValueError) as error:
        raise PhotoError('Не удалось запустить OCR. Состав можно ввести вручную.') from error

    if not text:
        raise PhotoError('На фото не удалось прочитать текст. Попробуйте более чёткий снимок.')
    return text
