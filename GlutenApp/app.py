# -*- coding: utf-8 -*-
"""Точка входа. Запуск: python app.py (из папки GlutenApp) или python GlutenApp/app.py."""
from flask import Flask, render_template, request

import models
from config import Config, LOCAL_DATABASE_URI
from extensions import db, login_manager
from local_database import init_local_database
from status import CONTAINS, SAFE, STATUS_STYLE, TRACES, UNVERIFIED, status_label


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

    from auth import bp as auth_bp
    from photo import bp as photo_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(photo_bp)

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
        products = (models.Product.query
                    .filter(models.Product.user_id.is_(None))
                    .order_by(models.Product.name)
                    .all())
        if search_query:
            search_term = search_query.casefold()
            products = [product for product in products if search_term in product.name.casefold()]
        return render_template(
            'catalog.html', products=products, style=STATUS_STYLE, search_query=search_query,
        )

    return app


if __name__ == '__main__':
    create_app().run(port=5000, debug=True)
