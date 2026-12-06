# -*- coding: utf-8 -*-
"""Настройки приложения. Значения берутся из переменных окружения или файла .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / '.env')

LOCAL_DATABASE_URI = 'sqlite:///gluten_free_local.sqlite3'


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-change-me')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or LOCAL_DATABASE_URI
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # фото для OCR не больше 5 МБ


class TestConfig(Config):
    """Настройки для тестов: отдельная изолированная БД."""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'TEST_DATABASE_URL',
        'postgresql+psycopg2://postgres:postgres@localhost:5432/gluten_free_app_test',
    )
