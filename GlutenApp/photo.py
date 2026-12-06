"""Загрузка фотографии состава и проверка отредактированного текста."""
from flask import Blueprint, render_template, request
from flask_login import current_user
from werkzeug.exceptions import RequestEntityTooLarge

from auth import check_csrf_token
from composition import check_composition
from models import Ingredient
from ocr import PhotoError, recognize_photo
from status import STATUS_STYLE


bp = Blueprint('photo', __name__)
bp.before_request(check_csrf_token)
MAX_COMPOSITION_LENGTH = 5000


@bp.errorhandler(RequestEntityTooLarge)
def photo_too_large(_error):
    return render_template('photo.html', error='Размер фотографии должен быть не больше 5 МБ.'), 413


@bp.route('/photo-check', methods=['GET', 'POST'])
def check():
    if request.method == 'GET':
        return render_template('photo.html')

    action = request.form.get('action')
    if action == 'recognize':
        photo = request.files.get('photo')
        if photo is None:
            return render_template('photo.html', error='Выберите файл JPG или PNG.'), 400
        try:
            text = recognize_photo(photo.stream)
        except PhotoError as error:
            return render_template('photo.html', error=str(error)), 400
        if len(text) > MAX_COMPOSITION_LENGTH:
            return render_template('photo.html', error='Обрежьте фото до области состава.'), 400
        return render_template('photo.html', text=text)

    text = request.form.get('composition', '').strip()
    if action != 'check' or not text or len(text) > MAX_COMPOSITION_LENGTH:
        return render_template('photo.html', error='Введите состав длиной до 5000 символов.'), 400
    intolerances = current_user.intolerances if current_user.is_authenticated else ()
    ingredients, status = check_composition(text, Ingredient.query.all(), intolerances)
    return render_template(
        'photo.html', text=text, ingredients=ingredients, status=status, style=STATUS_STYLE,
    )
