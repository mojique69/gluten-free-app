
# -*- coding: utf-8 -*-
"""Точка входа. Запуск: python app.py (из папки GlutenApp) или python GlutenApp/app.py."""
from flask import Flask, render_template, request, redirect, url_for, flash, abort, session
from flask_login import current_user, login_required
from secrets import compare_digest

import models
from config import Config, LOCAL_DATABASE_URI
from extensions import db, login_manager
from local_database import init_local_database
from status import CONTAINS, SAFE, STATUS_STYLE, TRACES, UNVERIFIED, status_label, intolerance_matches
from recipe_search import text_matches_query
from shopping_units import convert_amount, normalize_unit


def create_app(config_object=Config, *, instance_path=None):
    app = Flask(__name__, instance_path=instance_path)
    app.config.from_object(config_object)
    app.add_template_filter(status_label)

    db.init_app(app)
    if app.config['SQLALCHEMY_DATABASE_URI'] == LOCAL_DATABASE_URI:
        with app.app_context():
            init_local_database()

    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Войдите, чтобы открыть эту страницу.'
    login_manager.login_message_category = 'info'

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(models.User, int(user_id))

    from auth import bp as auth_bp, check_csrf_token
    from photo import bp as photo_bp
    from diary import bp as diary_bp

    # Проверяем CSRF для всех POST-маршрутов приложения, включая рецепты и покупки.
    app.before_request(check_csrf_token)

    app.register_blueprint(auth_bp)
    app.register_blueprint(photo_bp)
    app.register_blueprint(diary_bp)

    def require_csrf():
        expected = session.get('csrf_token', '')
        supplied = request.form.get('csrf_token', '')
        if not expected or not compare_digest(expected.encode(), supplied.encode()):
            abort(400, 'Защитный код формы недействителен. Обновите страницу и повторите действие.')

    def product_or_404(product_id):
        product = db.session.get(models.Product, product_id)
        if product is None:

            abort(404)
        return product

    def can_manage_product(product):
        return current_user.is_authenticated and product.user_id == current_user.id

    @app.route('/intolerances', methods=['GET', 'POST'])
    @login_required
    def intolerances():
        ingredients = models.Ingredient.query.order_by(models.Ingredient.name).all()
        if request.method == 'POST':
            require_csrf()
            raw_ids = request.form.getlist('ingredient_ids')
            selected_ids = {int(value) for value in raw_ids if value.isdigit()}
            valid_ids = {item.id for item in ingredients}
            if not selected_ids <= valid_ids:
                abort(400, 'Выбран неизвестный ингредиент.')
            current_user.intolerances = [item for item in ingredients if item.id in selected_ids]
            db.session.commit()
            flash('Личные непереносимости сохранены.', 'success')
            return redirect(url_for('intolerances'))
        selected_ids = {item.id for item in current_user.intolerances}
        return render_template('intolerances.html', ingredients=ingredients, selected_ids=selected_ids)

    @app.route('/my-products')
    @login_required
    def my_products():
        products = (models.Product.query.filter_by(user_id=current_user.id)
                    .order_by(models.Product.name).all())
        return render_template('my_products.html', products=products, style=STATUS_STYLE)

    @app.route('/my-products/new', methods=['GET', 'POST'])
    @login_required
    def create_product():
        ingredients = models.Ingredient.query.order_by(models.Ingredient.name).all()
        if request.method == 'POST':
            require_csrf()
            name = request.form.get('name', '').strip()
            raw_ids = request.form.getlist('ingredient_ids')
            selected_ids = {int(value) for value in raw_ids if value.isdigit()}
            if not 2 <= len(name) <= 150:
                flash('Название продукта должно содержать от 2 до 150 символов.', 'danger')
            elif any(existing.name.casefold() == name.casefold()
                     for existing in models.Product.query.filter_by(user_id=current_user.id).all()):
                flash('У вас уже есть продукт с таким названием.', 'warning')
            else:
                valid = models.Ingredient.query.filter(models.Ingredient.id.in_(selected_ids)).all()
                if len(valid) != len(selected_ids):
                    abort(400, 'Выбран неизвестный ингредиент.')
                product = models.Product(name=name, user_id=current_user.id, ingredients=valid)
                db.session.add(product)
                db.session.commit()
                flash('Ваш продукт добавлен.', 'success')
                return redirect(url_for('my_products'))
        return render_template('product_form.html', ingredients=ingredients, product=None, selected_ids=set())

    @app.route('/my-products/<int:product_id>/edit', methods=['GET', 'POST'])
    @login_required
    def edit_product(product_id):
        product = product_or_404(product_id)
        if not can_manage_product(product):
            abort(403)
        ingredients = models.Ingredient.query.order_by(models.Ingredient.name).all()
        if request.method == 'POST':
            require_csrf()
            name = request.form.get('name', '').strip()
            raw_ids = request.form.getlist('ingredient_ids')
            selected_ids = {int(value) for value in raw_ids if value.isdigit()}
            if not 2 <= len(name) <= 150:
                flash('Название продукта должно содержать от 2 до 150 символов.', 'danger')
            elif any(existing.id != product.id and existing.name.casefold() == name.casefold()
                     for existing in models.Product.query.filter_by(user_id=current_user.id).all()):
                flash('У вас уже есть продукт с таким названием.', 'warning')
            else:
                valid = models.Ingredient.query.filter(models.Ingredient.id.in_(selected_ids)).all()
                if len(valid) != len(selected_ids):
                    abort(400, 'Выбран неизвестный ингредиент.')
                product.name = name
                product.ingredients = valid
                db.session.commit()
                flash('Ваш продукт обновлён.', 'success')
                return redirect(url_for('product_detail', product_id=product.id))
        selected_ids = {item.id for item in product.ingredients}
        return render_template('product_form.html', ingredients=ingredients, product=product, selected_ids=selected_ids)

    @app.post('/my-products/<int:product_id>/delete')
    @login_required
    def delete_product(product_id):
        require_csrf()
        product = product_or_404(product_id)
        if not can_manage_product(product):
            abort(403)
        db.session.delete(product)
        db.session.commit()
        flash('Ваш продукт удалён.', 'success')
        return redirect(url_for('my_products'))

    @app.route('/product/<int:product_id>', methods=['GET', 'POST'])
    def product_detail(product_id):
        product = product_or_404(product_id)
        if product.user_id is not None and not can_manage_product(product):
            abort(404)
        if request.method == 'POST':
            if not current_user.is_authenticated:
                return redirect(url_for('auth.login', next=url_for('product_detail', product_id=product.id)))
            require_csrf()
            rating_raw = request.form.get('rating', '')
            comment = request.form.get('comment', '').strip()
            felt_worse = request.form.get('felt_worse') == '1'
            if not rating_raw.isdigit() or int(rating_raw) not in range(1, 6):
                flash('Оценка должна быть от 1 до 5.', 'danger')
            elif len(comment) > 2000:
                flash('Отзыв не должен превышать 2000 символов.', 'danger')
            else:
                review = models.Review.query.filter_by(user_id=current_user.id, product_id=product.id).first()
                if review is None:
                    review = models.Review(user_id=current_user.id, product_id=product.id)
                    db.session.add(review)
                review.rating = int(rating_raw)
                review.comment = comment or None
                review.felt_worse = felt_worse
                db.session.commit()
                flash('Ваш отзыв сохранён.', 'success')
                return redirect(url_for('product_detail', product_id=product.id))
        reviews = (models.Review.query.filter_by(product_id=product.id)
                   .order_by(models.Review.created_at.desc()).all())
        own_review = (models.Review.query.filter_by(user_id=current_user.id, product_id=product.id).first()
                      if current_user.is_authenticated else None)
        matching_ids = set()
        if current_user.is_authenticated:
            matching_ids = set(intolerance_matches(
                [ingredient.id for ingredient in product.ingredients],
                [ingredient.id for ingredient in current_user.intolerances]))
        matching = [ingredient for ingredient in product.ingredients if ingredient.id in matching_ids]
        contains_reasons = [i for i in product.ingredients if i.gluten_status == CONTAINS]
        traces_reasons = [i for i in product.ingredients if i.gluten_status == TRACES]
        unknown_reasons = [i for i in product.ingredients if i.gluten_status not in (CONTAINS, TRACES, SAFE)]
        average_rating = db.session.query(db.func.avg(models.Review.rating)).filter_by(product_id=product.id).scalar()
        felt_worse_count = models.Review.query.filter_by(product_id=product.id, felt_worse=True).count()
        return render_template('product_detail.html', product=product, reviews=reviews,
                               own_review=own_review, matching=matching, style=STATUS_STYLE,
                               contains_reasons=contains_reasons, traces_reasons=traces_reasons,
                               unknown_reasons=unknown_reasons, average_rating=average_rating,
                               felt_worse_count=felt_worse_count)

    @app.route('/recipes', methods=['GET', 'POST'])
    def recipes():
        """Поиск рецептов по названию/ингредиентам, подбор безопасных блюд и учёт продуктов дома."""
        ingredients = models.Ingredient.query.order_by(models.Ingredient.name).all()
        selected_ids = {int(v) for v in request.values.getlist('home_ingredients') if v.isdigit()}
        search_query = request.values.get('q', '').strip()
        only_safe = request.values.get('only_safe') == '1'

        intolerance_ids = (
            {ing.id for ing in current_user.intolerances}
            if current_user.is_authenticated else set()
        )

        all_recipes = models.Recipe.query.order_by(models.Recipe.title).all()
        results = []

        for recipe in all_recipes:
            is_safe = bool(recipe.items) and all(
                item.ingredient.gluten_status == SAFE and item.ingredient_id not in intolerance_ids
                for item in recipe.items
            )
            if only_safe and not is_safe:
                continue

            if search_query:
                in_title = text_matches_query(recipe.title, search_query)
                in_ingredients = any(text_matches_query(item.ingredient.name, search_query)
                                     for item in recipe.items)
                if not (in_title or in_ingredients):
                    continue

            available = [item for item in recipe.items if item.ingredient_id in selected_ids]
            missing = [item for item in recipe.items if item.ingredient_id not in selected_ids]
            contains_reasons = sorted({item.ingredient.name for item in recipe.items
                                       if item.ingredient.gluten_status == CONTAINS})
            traces_reasons = sorted({item.ingredient.name for item in recipe.items
                                     if item.ingredient.gluten_status == TRACES})
            unknown_reasons = (['Состав не указан'] if not recipe.items else
                               sorted({item.ingredient.name for item in recipe.items
                                       if item.ingredient.gluten_status not in (CONTAINS, TRACES, SAFE)}))
            intolerance_reasons = sorted({item.ingredient.name for item in recipe.items
                                          if item.ingredient_id in intolerance_ids})
            if selected_ids and not available:
                continue

            results.append({
                'recipe': recipe,
                'available': available,
                'missing': missing,
                'available_count': len(available),
                'total_count': len(recipe.items),
                'is_safe': is_safe,
                'contains_reasons': contains_reasons,
                'traces_reasons': traces_reasons,
                'unknown_reasons': unknown_reasons,
                'intolerance_reasons': intolerance_reasons,
            })

        # Сначала блюда, для которых нужно купить меньше ингредиентов; при равенстве
        # выше те, для которых дома уже есть больше продуктов.
        results.sort(key=lambda r: (len(r['missing']), -r['available_count'], r['recipe'].title))

        shopping_items = []
        if current_user.is_authenticated:
            shopping_items = (models.ShoppingListItem.query.filter_by(user_id=current_user.id)
                              .order_by(models.ShoppingListItem.id).all())

        return render_template(
            'recipes.html',
            ingredients=ingredients,
            results=results,
            selected_ids=selected_ids,
            search_query=search_query,
            only_safe=only_safe,
            shopping_items=shopping_items,
            style=STATUS_STYLE,
        )
    @app.post('/shopping/add/<int:recipe_id>')
    @login_required
    def add_recipe_missing_to_shopping(recipe_id):
        require_csrf()
        recipe = db.session.get(models.Recipe, recipe_id)
        if recipe is None:
            flash('Рецепт не найден.', 'warning')
            return redirect(url_for('recipes'))
        home_ids = {int(v) for v in request.form.getlist('home_ingredients') if v.isdigit()}
        added = 0
        updated = 0
        for item in recipe.items:
            if item.ingredient_id in home_ids:
                continue
            existing_items = models.ShoppingListItem.query.filter_by(
                user_id=current_user.id, ingredient_id=item.ingredient_id,
            ).all()
            merged = False
            for exists in existing_items:
                converted = convert_amount(item.amount, item.unit, exists.unit)
                if converted is not None:
                    exists.amount = (exists.amount or 0) + converted
                    updated += 1
                    merged = True
                    break
            if not merged:
                db.session.add(models.ShoppingListItem(
                    user_id=current_user.id,
                    ingredient_id=item.ingredient_id,
                    amount=item.amount,
                    unit=normalize_unit(item.unit),
                ))
                added += 1
        db.session.commit()
        flash(f'В список покупок добавлено: {added}, обновлено (суммировано): {updated}.', 'success')
        return redirect(url_for('recipes', q=request.form.get('q', ''),
                                only_safe=request.form.get('only_safe', ''),
                                home_ingredients=list(home_ids)))
    @app.post('/shopping/clear')
    @login_required
    def clear_shopping_list():
        require_csrf()
        models.ShoppingListItem.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        flash('Список покупок очищен.', 'success')
        return redirect(url_for('recipes'))

    @app.route('/help')
    def help_page():
        legend = [
            (SAFE, 'В учебном составе нет известных источников глютена. Это не гарантия безопасности реального товара.'),
            (TRACES, 'Возможен контакт с глютеном при производстве; проверьте предупреждения на упаковке.'),
            (CONTAINS, 'В составе указан ингредиент, содержащий глютен.'),
            (UNVERIFIED, 'Состава или данных недостаточно для оценки.'),
        ]
        return render_template('help.html', legend=legend, style=STATUS_STYLE)

    @app.route('/')
    def index():
        """Приветственная страница."""
        legend = [
            (SAFE, 'В учебном составе нет известных источников глютена. Проверьте маркировку товара.'),
            (TRACES, 'По ингредиентам возможен контакт с глютеном при производстве, например у овса.'),
            (CONTAINS, 'В указанном составе есть ингредиент с глютеном.'),
            (UNVERIFIED, 'Состав отсутствует или данных об ингредиентах недостаточно.'),
        ]
        return render_template('home.html', legend=legend, style=STATUS_STYLE)

    @app.route('/catalog')
    def catalog():
        """Каталог продуктов с автоматическим статусом по составу."""
        search_query = request.args.get('q', '').strip()
        query = models.Product.query.filter(
            (models.Product.user_id.is_(None)) |
            (models.Product.user_id == current_user.id if current_user.is_authenticated else models.Product.id == -1)
        ).order_by(models.Product.name)
        products = query.all()
        if search_query:
            search_term = search_query.casefold()
            products = [product for product in products if search_term in product.name.casefold()]
        return render_template(
            'catalog.html', products=products, style=STATUS_STYLE, search_query=search_query,
        )

    return app


if __name__ == '__main__':
    create_app().run(port=5000, debug=True)
