import re

from app import create_app
from config import Config, LOCAL_DATABASE_URI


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

    restarted = create_app(LocalConfig, instance_path=str(tmp_path))
    with restarted.test_client() as client:
        response = client.get('/catalog')
        assert response.status_code == 200
        assert response.get_data(as_text=True).count('Хлеб пшеничный') == 1
        response = client.post('/login', data=dict(credentials, csrf_token=_csrf_for(client, '/login')))
        assert response.status_code == 302
        assert response.location == '/catalog'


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
