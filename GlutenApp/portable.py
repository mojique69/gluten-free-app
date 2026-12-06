"""Точка входа для готовой сборки Windows."""
import os
import sys
import webbrowser
from pathlib import Path
from secrets import token_hex
from threading import Thread

from waitress import create_server

from app import create_app
from config import Config, LOCAL_DATABASE_URI


class PortableConfig(Config):
    SQLALCHEMY_DATABASE_URI = LOCAL_DATABASE_URI
    SECRET_KEY = token_hex(32)


def main():
    if getattr(sys, 'frozen', False):
        os.chdir(sys._MEIPASS)
    data_dir = Path(os.environ['LOCALAPPDATA']) / 'GlutenFreeApp'
    app = create_app(PortableConfig, instance_path=str(data_dir))
    server = create_server(app, host='127.0.0.1', port=0)
    url = f'http://127.0.0.1:{server.effective_port}/'

    print(f'GlutenFree App: {url}', flush=True)
    print('Чтобы остановить сайт, закройте это окно или нажмите Ctrl+C.', flush=True)
    Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    server.run()


if __name__ == '__main__':
    main()
