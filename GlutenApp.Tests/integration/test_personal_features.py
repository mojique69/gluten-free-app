import re

from app import create_app
from config import Config, LOCAL_DATABASE_URI
from extensions import db
from models import FoodDiaryEntry, Ingredient, Product, Review, User
from status import UNVERIFIED


class LocalConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = LOCAL_DATABASE_URI


def csrf(client, path):
    html = client.get(path).get_data(as_text=True)
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match
    return match.group(1)


def register(client, login):
    token = csrf(client, '/register')
    response = client.post('/register', data={
        'login': login, 'password': 'test-password-123', 'csrf_token': token,
    })
    assert response.status_code == 302


def test_user_can_save_private_intolerances_and_see_product_match(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    with app.test_client() as client:
        register(client, 'alice')
        with app.app_context():
            wheat = Ingredient.query.filter_by(name='пшеничная мука').one()
            wheat_id = wheat.id
        token = csrf(client, '/intolerances')
        response = client.post('/intolerances', data={
            'csrf_token': token, 'ingredient_ids': str(wheat_id),
        })
        assert response.status_code == 302
        catalog = client.get('/catalog').get_data(as_text=True)
        assert 'пшеничная мука' in catalog
        assert 'Мои непереносимости' in catalog


def test_own_product_is_private_and_empty_composition_unverified(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    alice = app.test_client()
    register(alice, 'alice')
    token = csrf(alice, '/my-products/new')
    response = alice.post('/my-products/new', data={
        'csrf_token': token, 'name': 'Мой тестовый батончик',
    })
    assert response.status_code == 302
    page = alice.get('/my-products').get_data(as_text=True)
    assert 'Мой тестовый батончик' in page

    bob = app.test_client()
    register(bob, 'bob')
    assert 'Мой тестовый батончик' not in bob.get('/catalog').get_data(as_text=True)
    with app.app_context():
        product = Product.query.filter_by(name='Мой тестовый батончик').one()
        assert product.status == UNVERIFIED


def test_review_can_be_created_and_updated_once_per_user_product(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    client = app.test_client()
    register(client, 'reviewer')
    with app.app_context():
        product = Product.query.filter_by(name='Рисовая лапша', user_id=None).one()
        product_id = product.id
    token = csrf(client, f'/product/{product_id}')
    response = client.post(f'/product/{product_id}', data={
        'csrf_token': token, 'rating': '4', 'comment': 'Хороший учебный пример',
        'felt_worse': '1',
    })
    assert response.status_code == 302
    token = csrf(client, f'/product/{product_id}')
    response = client.post(f'/product/{product_id}', data={
        'csrf_token': token, 'rating': '5', 'comment': 'Обновлённый отзыв',
    })
    assert response.status_code == 302
    with app.app_context():
        reviews = Review.query.filter_by(product_id=product_id).all()
        assert len(reviews) == 1
        assert reviews[0].rating == 5
        assert reviews[0].comment == 'Обновлённый отзыв'
        assert reviews[0].felt_worse is False


def test_user_cannot_delete_another_users_product(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    alice = app.test_client()
    register(alice, 'alice')
    token = csrf(alice, '/my-products/new')
    alice.post('/my-products/new', data={
        'csrf_token': token, 'name': 'Продукт Алисы',
    })
    with app.app_context():
        product_id = Product.query.filter_by(name='Продукт Алисы').one().id

    bob = app.test_client()
    register(bob, 'bob')
    assert bob.get(f'/product/{product_id}').status_code == 404
    token = csrf(bob, '/my-products')
    response = bob.post(f'/my-products/{product_id}/delete', data={'csrf_token': token})
    assert response.status_code == 403


def test_diary_saves_private_entry_and_updates_weekly_statistics(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    alice = app.test_client()
    assert alice.get('/diary').status_code == 302
    register(alice, 'alice')
    with app.app_context():
        product_id = Product.query.filter_by(name='Рисовая лапша').one().id

    response = alice.post('/diary', data={
        'csrf_token': csrf(alice, '/diary'),
        'target': f'product:{product_id}', 'feeling': 'bad', 'note': 'Личная запись Алисы',
    })
    assert response.status_code == 302
    with app.app_context():
        entry = FoodDiaryEntry.query.one()
        assert entry.user_id == User.query.filter_by(login='alice').one().id
        assert entry.product_id == product_id
        assert entry.feeling == 'bad'
    page = alice.get('/diary').get_data(as_text=True)
    assert 'История питания (1)' in page
    assert 'Плохо: 1' in page
    assert 'Личная запись Алисы' in page

    bob = app.test_client()
    register(bob, 'bob')
    other_page = bob.get('/diary').get_data(as_text=True)
    assert 'История питания (0)' in other_page
    assert 'Личная запись Алисы' not in other_page
