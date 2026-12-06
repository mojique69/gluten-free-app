"""Локальное распознавание текста с JPG и PNG."""
import os
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from tesserocr import PSM, PyTessBaseAPI


MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_PHOTO_PIXELS = 24_000_000
MAX_OCR_SIDE = 2600
OCR_TIMEOUT_MS = 10_000
TESSDATA_DIR = Path(
    getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1] / 'build' / 'ocr')
) / 'tessdata'


class PhotoError(Exception):
    """Фото или результат распознавания нельзя обработать."""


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
            image = background.convert('L')
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise PhotoError('Не удалось прочитать изображение. Выберите исправный файл JPG или PNG.') from error

    if not all((TESSDATA_DIR / f'{language}.traineddata').is_file() for language in ('rus', 'eng')):
        raise PhotoError('Языковые файлы OCR отсутствуют. Пока можно ввести состав вручную.')

    try:
        # Относительный путь позволяет Tesseract открыть модели в папке с кириллицей на Windows.
        model_path = os.path.relpath(TESSDATA_DIR) if os.name == 'nt' else str(TESSDATA_DIR)
        with PyTessBaseAPI(path=model_path, lang='rus+eng', psm=PSM.SINGLE_BLOCK) as engine:
            engine.SetImage(image)
            if not engine.Recognize(timeout=OCR_TIMEOUT_MS):
                raise PhotoError('Распознавание не завершилось. Попробуйте обрезать фото до области состава.')
            text = engine.GetUTF8Text().strip()
    except (RuntimeError, ValueError) as error:
        raise PhotoError('Не удалось запустить OCR. Состав можно ввести вручную.') from error

    if not text:
        raise PhotoError('На фото не удалось прочитать текст. Попробуйте более чёткий снимок.')
    return text
