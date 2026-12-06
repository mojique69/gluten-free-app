# -*- coding: utf-8 -*-
"""Точка входа. Запуск: python app.py (из папки GlutenApp) или python GlutenApp/app.py."""
from flask import Flask, render_template

import models
from config import Config, LOCAL_DATABASE_URI
from extensions import db, login_manager
from local_database import init_local_database
from status import CONTAINS, SAFE, STATUS_STYLE, TRACES, UNVERIFIED


def create_app(config_object=Config, *, instance_path=None):
    app = Flask(__name__, instance_path=instance_path)
    app.config.from_object(config_object)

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
    app.register_blueprint(auth_bp)

    @app.route('/')
    def index():
        """Приветственная страница."""
        legend = [
            (SAFE, 'Состав известен, глютена в нём нет.'),
            (TRACES, 'Есть ингредиент, который может содержать примеси глютена (например, овёс).'),
            (CONTAINS, 'В составе есть глютен.'),
            (UNVERIFIED, 'Состава нет или в нём есть неизвестный ингредиент: проверьте упаковку.'),
        ]
        return render_template('home.html', legend=legend, style=STATUS_STYLE)

    @app.route('/catalog')
    def catalog():
        """Каталог продуктов с автоматическим статусом по составу."""
        products = (models.Product.query
                    .filter(models.Product.user_id.is_(None))
                    .order_by(models.Product.name)
                    .all())
        return render_template('catalog.html', products=products, style=STATUS_STYLE)

    return app


if __name__ == '__main__':
    create_app().run(port=5000, debug=True)
