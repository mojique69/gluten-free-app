from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from ocr import PhotoError, _clean_ocr_text, recognize_photo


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


def test_cleanup_preserves_words_punctuation_and_late_warnings():
    text = (
        'РИСОВЫЕ ХЛЕБЦЫ\n\n'
        'Состав: соль, соус-маринад «Домашний».\n'
        'Переработано на общей линии.\n\n'
        'Пищевая ценность: 300 ккал.\n'
        'Может содержать следы ячменя.'
    )

    assert _clean_ocr_text(text) == (
        'Состав: соль, соус-маринад «Домашний».\n'
        'Переработано на общей линии.\n'
        'Пищевая ценность: 300 ккал.\n'
        'Может содержать следы ячменя.'
    )
