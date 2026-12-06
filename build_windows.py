"""Собирает ZIP с автономным приложением для Windows x64."""
import subprocess
import sys
import sysconfig
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from prepare_ocr import prepare_ocr


ROOT = Path(__file__).resolve().parent
APP_NAME = 'GlutenFreeApp'
LICENSE_PACKAGES = (
    'Flask', 'Flask-Login', 'Flask-SQLAlchemy', 'SQLAlchemy',
    'Jinja2', 'MarkupSafe', 'Werkzeug', 'blinker', 'click', 'itsdangerous',
    'python-dotenv', 'typing-extensions', 'colorama', 'waitress',
    'PyInstaller', 'setuptools', 'packaging', 'Pillow', 'tesserocr',
)


def main():
    if sysconfig.get_platform() != 'win-amd64':
        raise SystemExit('Для этой сборки нужен Python x64 на Windows.')

    tessdata = prepare_ocr()
    ocr_libraries = distribution('tesserocr').locate_file('tesserocr.libs')
    subprocess.run(
        [
            sys.executable, '-m', 'PyInstaller', '--onefile', '--name', APP_NAME,
            '--exclude-module', 'psycopg2',
            '--add-data', 'seed.sql:.',
            '--add-data', 'GlutenApp/templates:templates',
            '--add-data', 'GlutenApp/static:static',
            '--add-data', f'{tessdata}:tessdata',
            '--add-binary', f'{ocr_libraries / "*.dll"}:tesserocr.libs',
            'GlutenApp/portable.py',
        ],
        cwd=ROOT,
        check=True,
    )

    exe = ROOT / 'dist' / f'{APP_NAME}.exe'
    archive_path = exe.with_name(f'{APP_NAME}-Windows-x64.zip')
    with ZipFile(archive_path, 'w', ZIP_DEFLATED) as archive:
        archive.write(exe, exe.name)
        archive.write(Path(sys.base_prefix) / 'LICENSE.txt', 'licenses/Python/LICENSE.txt')
        archive.write(tessdata / 'LICENSE', 'licenses/tessdata_fast/LICENSE')
        for name in LICENSE_PACKAGES:
            package = distribution(name)
            for file in package.files or ():
                if 'licenses' in file.parts or file.name.lower().startswith(('license', 'copying', 'notice')):
                    archive.write(package.locate_file(file), f'licenses/{name}/{file.as_posix()}')

    print(archive_path)


if __name__ == '__main__':
    main()
