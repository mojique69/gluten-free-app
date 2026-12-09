import re

from app import create_app
from config import Config, LOCAL_DATABASE_URI
from extensions import db
from models import Ingredient, Product, Recipe, Review, ShoppingListItem
from shopping_units import convert_amount, normalize_unit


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


def recipe_titles(html):
    return re.findall(r'<h3 class="h5 card-title mb-1">(.*?)</h3>', html)


def test_recipe_search_tomato_synonyms_return_same_recipes(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    with app.test_client() as client:
        tomatoes = client.get('/recipes?q=помидоры')
        tomatos = client.get('/recipes?q=томаты')
        assert tomatoes.status_code == tomatos.status_code == 200
        assert recipe_titles(tomatoes.get_data(as_text=True)) == recipe_titles(tomatos.get_data(as_text=True))
        assert len(recipe_titles(tomatoes.get_data(as_text=True))) == 4


def test_recipe_sort_prioritizes_fewer_missing_ingredients(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    with app.app_context():
        tomato_id = Ingredient.query.filter_by(name='помидоры').one().id
        all_recipes = Recipe.query.all()
        expected = sorted(all_recipes, key=lambda recipe: (
            sum(item.ingredient_id != tomato_id for item in recipe.items),
            -sum(item.ingredient_id == tomato_id for item in recipe.items),
            recipe.title,
        ))
        expected_titles = [recipe.title for recipe in expected]
    with app.test_client() as client:
        response = client.get('/recipes', query_string={'home_ingredients': str(tomato_id)})
        assert response.status_code == 200
        assert recipe_titles(response.get_data(as_text=True)) == expected_titles


def test_shopping_units_convert_only_compatible_dimensions():
    assert convert_amount(1000, 'г', 'кг') == 1
    assert convert_amount(1, 'кг', 'г') == 1000
    assert convert_amount(1500, 'мл', 'л') == 1.5
    assert convert_amount(2, 'шт', 'шт.') == 2
    assert convert_amount(100, 'г', 'шт.') is None
    assert convert_amount(1, 'ст. л.', 'мл') is None
    assert normalize_unit('ШТ') == 'шт.'


def test_shopping_add_and_clear_require_server_side_csrf(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    client = app.test_client()
    register(client, 'shopper')
    with app.app_context():
        recipe_id = Recipe.query.first().id

    assert client.post(f'/shopping/add/{recipe_id}').status_code == 400
    token = csrf(client, '/recipes')
    response = client.post(f'/shopping/add/{recipe_id}', data={'csrf_token': token})
    assert response.status_code == 302
    with app.app_context():
        assert ShoppingListItem.query.filter_by(user_id=1).count() > 0

    assert client.post('/shopping/clear').status_code == 400
    token = csrf(client, '/recipes')
    response = client.post('/shopping/clear', data={'csrf_token': token})
    assert response.status_code == 302
    with app.app_context():
        assert ShoppingListItem.query.filter_by(user_id=1).count() == 0


def test_personal_product_can_be_edited_and_review_metrics_are_displayed(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    client = app.test_client()
    register(client, 'editor')
    token = csrf(client, '/my-products/new')
    response = client.post('/my-products/new', data={
        'csrf_token': token, 'name': 'Мой продукт',
    })
    assert response.status_code == 302
    with app.app_context():
        product_id = Product.query.filter_by(name='Мой продукт').one().id
        ingredient_id = Ingredient.query.filter_by(name='помидоры').one().id

    token = csrf(client, f'/my-products/{product_id}/edit')
    response = client.post(f'/my-products/{product_id}/edit', data={
        'csrf_token': token, 'name': 'Обновлённый продукт', 'ingredient_ids': str(ingredient_id),
    })
    assert response.status_code == 302
    page = client.get(f'/product/{product_id}').get_data(as_text=True)
    assert 'Обновлённый продукт' in page

    with app.app_context():
        product = Product.query.get(product_id)
        db.session.add(Review(user_id=1, product_id=product.id, rating=4,
                              felt_worse=True, comment='Тестовый отзыв'))
        db.session.commit()
    page = client.get(f'/product/{product_id}').get_data(as_text=True)
    assert '4.0 / 5' in page
    assert 'Отметок «стало хуже»:</strong> 1' in page
    assert 'не подтверждает безопасность конкретной упаковки' in page


def test_help_page_has_status_legend_and_photo_steps(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    with app.test_client() as client:
        response = client.get('/help')
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert 'Расшифровка статусов' in html
        assert 'Как проверить состав по фотографии' in html
        assert 'Сверьте распознанный текст с упаковкой' in html


def test_product_card_separates_gluten_traces_and_personal_reasons(tmp_path):
    app = create_app(LocalConfig, instance_path=str(tmp_path))
    client = app.test_client()
    register(client, 'sensitive_user')
    with app.app_context():
        flour_id = Ingredient.query.filter_by(name='пшеничная мука').one().id
        bread_id = Product.query.filter_by(name='Хлеб пшеничный', user_id=None).one().id
        oats_id = Product.query.filter_by(name='Овсяные хлопья', user_id=None).one().id
    token = csrf(client, '/intolerances')
    response = client.post('/intolerances', data={
        'csrf_token': token, 'ingredient_ids': str(flour_id),
    })
    assert response.status_code == 302

    bread_page = client.get(f'/product/{bread_id}').get_data(as_text=True)
    assert 'Содержит глютен:' in bread_page
    assert 'Ваши личные непереносимости:' in bread_page

    recipe_page = client.get('/recipes', query_string={'q': 'блины'}).get_data(as_text=True)
    assert 'Содержит глютен:' in recipe_page
    assert 'Ваши непереносимости:' in recipe_page

    oats_page = client.get(f'/product/{oats_id}').get_data(as_text=True)
    assert 'Возможны следы глютена:' in oats_page
