# -*- coding: utf-8 -*-
"""Общие объекты расширений Flask (создаются один раз, подключаются в create_app)."""
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
login_manager = LoginManager()
