"""Локальное распознавание текста с JPG и PNG."""
import os
import re
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps, UnidentifiedImageError
from tesserocr import PSM, PyTessBaseAPI

MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_PHOTO_PIXELS = 24_000_000
MAX_OCR_SIDE = 2600
MIN_OCR_SIDE = 1600
OCR_TIMEOUT_MS = 10_000
TESSDATA_DIR = Path(
    getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1] / 'build' / 'ocr')
) / 'tessdata'

# Исправление частых опечаток Tesseract на глянцевых упаковках
OCR_TYPO_FIXES = [
    (r'(?i)\bcoc[rt]a[mn]\b\s*:?', 'Состав:'),
    (r'(?i)\bсоста[вм]\b\s*:?', 'Состав:'),
    (r'(?i)\bкру[цч]а\b', 'крупа'),
    (r'(?i)\bcot\.?\b', 'соль'),
    (r'(?i)\bсо[лн][ьи]\b', 'соль'),
    (r'(?i)\bглю[зт][еэ]н', 'глютен'),
    (r'(?i)\bзлако[вг]\b', 'злаков'),
    (r'(?i)\bсодоржа[щш]их\b', 'содержащих'),
    (r'(?i)\bсодержа[щш]их\b', 'содержащих'),
    (r'(?i)\bпереработ[а-я]*', 'переработки'),
    (r'(?i)\bпш[еэ]ничн', 'пшеничн'),
    (r'(?i)\bячмен', 'ячмен'),
    (r'(?i)\bовсян', 'овсян'),
    (r'(?i)\bржа[нн]', 'ржан'),
]


class PhotoError(Exception):
    """Фото или результат распознавания нельзя обработать."""


def _prepare_variants(image: Image.Image) -> list[Image.Image]:
    """Готовит 2 варианта картинки: обычный контрастный и инвертированный (для тёмных пачек)."""
    gray = image.convert('L')

    # Увеличиваем мелкий текст состава
    w, h = gray.size
    if max(w, h) < MIN_OCR_SIDE:
        scale = min(2.5, MIN_OCR_SIDE / max(w, h))
        gray = gray.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    # Повышаем контраст и резкость без агрессивного стирания букв
    normal = ImageOps.autocontrast(gray, cutoff=1)
    normal = ImageEnhance.Sharpness(normal).enhance(1.8)

    # Второй вариант: инверсия (белый текст на синем/чёрном фоне -> чёрный на белом)
    inverted = ImageOps.invert(normal)

    return [normal, inverted]


def _score_russian_text(text: str) -> int:
    """Оценивает качество распознавания по количеству осмысленных русских букв."""
    cyrillic = len(re.findall(r'[а-яА-ЯёЁ]', text))
    # Бонус, если нашлись ключевые слова состава
    bonus = 30 if re.search(r'(?i)(состав|крупа|мука|сахар|соль|глютен|молоко)', text) else 0
    return cyrillic + bonus


def _clean_ocr_text(raw_text: str) -> str:
    """Очищает текст от мусора и исправляет частые опечатки."""
    cleaned = re.sub(r'-\s*\n\s*', '', raw_text)
    cleaned = re.sub(r'[«»“”"\'№|_~`^><©®{}]', '', cleaned)

    for pattern, replacement in OCR_TYPO_FIXES:
        cleaned = re.sub(pattern, replacement, cleaned)

    # Если нашлось слово "Состав:", отрезаем маркетинговый заголовок сверху
    match = re.search(r'(?i)\bсостав\s*:', cleaned)
    if match:
        cleaned = cleaned[match.start():]

    # Отрезаем таблицу БЖУ внизу
    end_match = re.search(r'(?i)\b(пи[щц]евая\s+ценность|энергетическая\s+ценность|условия\s+хранения)\b', cleaned)
    if end_match:
        cleaned = cleaned[:end_match.start()]

    lines = [line.strip(' ,.;:') for line in cleaned.splitlines() if line.strip()]
    return '\n'.join(lines)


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
            oriented.thumbnail((MAX_OCR_SIDE, MAX_OCR_SIDE))
            background = Image.new('RGBA', oriented.size, 'white')
            background.alpha_composite(oriented.convert('RGBA'))
            variants = _prepare_variants(background)
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise PhotoError('Не удалось прочитать изображение. Выберите исправный файл JPG или PNG.') from error

    if not all((TESSDATA_DIR / f'{language}.traineddata').is_file() for language in ('rus', 'eng')):
        raise PhotoError('Языковые файлы OCR отсутствуют. Пока можно ввести состав вручную.')

    best_raw = ''
    best_score = -1

    try:
        model_path = os.path.relpath(TESSDATA_DIR) if os.name == 'nt' else str(TESSDATA_DIR)
        with PyTessBaseAPI(path=model_path, lang='rus+eng', psm=PSM.SINGLE_BLOCK) as engine:
            for variant in variants:
                engine.SetImage(variant)
                if engine.Recognize(timeout=OCR_TIMEOUT_MS):
                    candidate = engine.GetUTF8Text().strip()
                    score = _score_russian_text(candidate)
                    if score > best_score:
                        best_score = score
                        best_raw = candidate
    except (RuntimeError, ValueError) as error:
        raise PhotoError('Не удалось запустить OCR. Состав можно ввести вручную.') from error

    text = _clean_ocr_text(best_raw)
    if not text:
        raise PhotoError('На фото не удалось прочитать текст. Попробуйте более чёткий снимок.')
    return text
