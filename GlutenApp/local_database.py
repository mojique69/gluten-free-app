"""Создание и заполнение локальной SQLite при первом запуске."""
import sys
from pathlib import Path
from sqlite3 import complete_statement

from sqlalchemy import event

from extensions import db


RESOURCE_DIR = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))
SEED_FILE = RESOURCE_DIR / 'seed.sql'


def init_local_database():
    engine = db.engine

    @event.listens_for(engine, 'connect')
    def enable_foreign_keys(connection, _record):
        cursor = connection.execute('PRAGMA foreign_keys = ON')
        cursor.close()

    with engine.begin() as connection:
        # Проверяем метку под блокировкой, чтобы два запуска не загрузили справочник дважды.
        connection.exec_driver_sql('BEGIN IMMEDIATE')
        if connection.exec_driver_sql('PRAGMA user_version').scalar_one():
            # Подхватываем новые таблицы моделей в уже созданной локальной БД.
            db.metadata.create_all(connection)
            return

        db.metadata.create_all(connection)

        statement = ''
        for line in SEED_FILE.read_text(encoding='utf-8').splitlines(keepends=True):
            statement += line
            if complete_statement(statement):
                connection.exec_driver_sql(statement)
                statement = ''

        if statement.strip():
           raise ValueError(f'Незавершённая SQL-команда в {SEED_FILE.name}, начинается с:\n{statement[:300]}')


        connection.exec_driver_sql('PRAGMA user_version = 1')
