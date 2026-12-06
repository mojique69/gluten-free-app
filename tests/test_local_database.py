from app import create_app
from config import Config, LOCAL_DATABASE_URI


def test_local_catalog_and_account_survive_restart(tmp_path):
    class LocalConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = LOCAL_DATABASE_URI

    app = create_app(LocalConfig, instance_path=str(tmp_path))
    credentials = {'login': 'local_user', 'password': 'local-test-password'}
    with app.test_client() as client:
        response = client.get('/catalog')
        assert response.status_code == 200
        assert 'Хлеб пшеничный' in response.get_data(as_text=True)
        assert 'Содержит глютен' in response.get_data(as_text=True)
        assert client.post('/register', data=credentials).location == '/catalog'

    restarted = create_app(LocalConfig, instance_path=str(tmp_path))
    with restarted.test_client() as client:
        response = client.get('/catalog')
        assert response.status_code == 200
        assert response.get_data(as_text=True).count('Хлеб пшеничный') == 1
        assert client.post('/login', data=credentials).location == '/catalog'
