from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from ocr import PhotoError, recognize_photo


def test_recognize_tilted_russian_label():
    fixture = Path(__file__).parent / 'fixtures' / 'tilted-russian-label.jpg'
    with fixture.open('rb') as photo:
        text = recognize_photo(photo)

    assert text == 'Состав: рисовая мука, сахар, соль.\nМожет содержать следы пшеницы.'


def test_recognize_blank_image():
    photo = BytesIO()
    Image.new('L', (630, 210), 82).save(photo, format='PNG')
    photo.seek(0)

    with pytest.raises(PhotoError, match='не удалось прочитать текст'):
        recognize_photo(photo)
