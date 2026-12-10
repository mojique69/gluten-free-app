import re
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont
from werkzeug.security import check_password_hash

from app import create_app
from config import Config, LOCAL_DATABASE_URI
from models import User


class LocalConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = LOCAL_DATABASE_URI


def _csrf_for(client, path):
    page = client.get(path).get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', page)
    assert token is not None
    return token.group(1)


def test_local_catalog_and_account_survive_restart(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    credentials = {'login': 'local_user', 'password': 'local-test-password'}
    with app.test_client() as client:
        response = client.get('/catalog')
        assert response.status_code == 200
        assert 'Хлеб пшеничный' in response.get_data(as_text=True)
        assert 'Содержит глютен' in response.get_data(as_text=True)
        response = client.post('/register', data=dict(credentials, csrf_token=_csrf_for(client, '/register')))
        assert response.status_code == 302
        assert response.location == '/catalog'
        with app.app_context():
            password_hash = User.query.filter_by(login=credentials['login']).one().password_hash
            assert password_hash != credentials['password']
            assert check_password_hash(password_hash, credentials['password'])

    restarted = create_app(LocalConfig, instance_path=str(tmp_path))
    with restarted.test_client() as client:
        response = client.get('/catalog')
        assert response.status_code == 200
        assert response.get_data(as_text=True).count('Хлеб пшеничный') == 1
        invalid = dict(credentials, password='wrong-password', csrf_token=_csrf_for(client, '/login'))
        assert 'Неверный логин или пароль.' in client.post('/login', data=invalid).get_data(as_text=True)
        response = client.post('/login', data=dict(credentials, csrf_token=_csrf_for(client, '/login')))
        assert response.status_code == 302
        assert response.location == '/catalog'


def test_catalog_search_matches_partial_names_case_insensitively(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    client = app.test_client()

    full_catalog = client.get('/catalog').get_data(as_text=True)
    blank_search = client.get('/catalog', query_string={'q': '  '})
    assert blank_search.status_code == 200
    assert blank_search.get_data(as_text=True) == full_catalog

    response = client.get('/catalog', query_string={'q': ' РИС '})
    assert response.status_code == 200
    results = response.get_data(as_text=True)
    assert 'Рисовая лапша' in results
    assert 'Мука рисовая' in results
    assert 'Хлеб пшеничный' not in results
    assert 'value="РИС"' in results

    response = client.get('/catalog', query_string={'q': 'несуществующийтестовыйпродукт'})
    assert response.status_code == 200
    assert 'Ничего не найдено.' in response.get_data(as_text=True)
    assert 'Рисовая лапша' not in response.get_data(as_text=True)


def test_photo_check_uses_edited_text(tmp_path, monkeypatch):
    import photo

    app = create_app(LocalConfig, instance_path=str(tmp_path))
    client = app.test_client()
    token = _csrf_for(client, '/photo-check')
    monkeypatch.setattr(photo, 'recognize_photo', lambda stream: 'пшеничная')

    response = client.post('/photo-check', data={
        'action': 'recognize', 'csrf_token': token, 'photo': (BytesIO(b'image'), 'label.png'),
    })
    assert response.status_code == 200
    assert 'пшеничная</textarea>' in response.get_data(as_text=True)

    response = client.post('/photo-check', data={
        'action': 'check', 'csrf_token': token, 'composition': 'пшеничная мука, добавка X',
    })
    assert response.status_code == 200
    assert 'Содержит глютен' in response.get_data(as_text=True)
    assert 'Нет в справочнике' in response.get_data(as_text=True)
    assert client.post('/photo-check', data={'action': 'check', 'composition': 'рис'}).status_code == 400


def test_photo_check_recognizes_image_with_bundled_models(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    client = app.test_client()
    image = Image.new('RGB', (900, 200), 'white')
    font = ImageFont.load_default(size=56)
    ImageDraw.Draw(image).text((30, 45), 'Ingredients: rice flour, salt', font=font, fill='black')
    photo = BytesIO()
    image.save(photo, format='PNG')
    photo.seek(0)

    response = client.post('/photo-check', data={
        'action': 'recognize',
        'csrf_token': _csrf_for(client, '/photo-check'),
        'photo': (photo, 'label.png'),
    })

    assert response.status_code == 200
    assert 'Ingredients: rice flour, salt</textarea>' in response.get_data(as_text=True)


def test_photo_check_reads_sideways_label_with_light_text(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    client = app.test_client()
    image = Image.new('L', (630, 180), 38)
    font = ImageFont.load_default(size=27)
    ImageDraw.Draw(image).multiline_text(
        (24, 30), 'Ingredients: rice flour, salt.\nMay contain traces of wheat.',
        font=font, fill=228, spacing=8,
    )
    photo = BytesIO()
    image.transpose(Image.Transpose.ROTATE_90).save(photo, format='PNG')
    photo.seek(0)

    response = client.post('/photo-check', data={
        'action': 'recognize',
        'csrf_token': _csrf_for(client, '/photo-check'),
        'photo': (photo, 'label.png'),
    })

    assert response.status_code == 200
    assert 'Ingredients: rice flour, salt.\nMay contain traces of wheat.</textarea>' in response.get_data(as_text=True)


def test_photo_check_rejects_non_image_files(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    client = app.test_client()
    response = client.post('/photo-check', data={
        'action': 'recognize',
        'csrf_token': _csrf_for(client, '/photo-check'),
        'photo': (BytesIO(b'not an image'), 'label.jpg'),
    })
    assert response.status_code == 400
    assert 'Не удалось прочитать изображение' in response.get_data(as_text=True)


def test_auth_rejects_missing_or_wrong_csrf_and_requires_post_for_logout(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    client = app.test_client()
    credentials = {'login': 'csrf_user', 'password': 'local-test-password'}
    registration_token = _csrf_for(client, '/register')
    assert client.post('/register', data=credentials).status_code == 400
    assert client.post('/register', data=dict(credentials, csrf_token='ошибка')).status_code == 400
    assert client.post('/register', data=dict(credentials, csrf_token=registration_token)).status_code == 302

    logout_token = _csrf_for(client, '/catalog')
    assert client.get('/logout').status_code == 405
    assert client.post('/logout').status_code == 400
    assert client.post('/logout', data={'csrf_token': registration_token}).status_code == 400
    assert client.post('/logout', data={'csrf_token': logout_token}).location == '/'

    login_token = _csrf_for(client, '/login')
    assert client.post('/login', data=credentials).status_code == 400
    other_client = app.test_client()
    _csrf_for(other_client, '/login')
    assert other_client.post('/login', data=dict(credentials, csrf_token=login_token)).status_code == 400
    assert client.post('/login', data=dict(credentials, csrf_token=login_token)).location == '/catalog'
