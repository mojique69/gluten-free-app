# -*- coding: utf-8 -*-
"""Настройки приложения. Значения берутся из переменных окружения или файла .env."""
import os
from pathlib import Path
from secrets import token_hex

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / '.env')

LOCAL_DATABASE_URI = 'sqlite:///gluten_free_local.sqlite3'


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or token_hex(32)
    SESSION_COOKIE_SAMESITE = 'Lax'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or LOCAL_DATABASE_URI
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024 + 64 * 1024  # Фото и служебные поля формы.
