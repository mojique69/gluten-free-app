# GlutenFree App - веб-приложение для людей на безглютеновой диете

Учебный проект по дисциплине **«Разработка программных систем»** (СПбГТИ(ТУ), направление 09.03.01 «Информатика и вычислительная техника», группа 4504).

Веб-приложение помогает людям с целиакией и непереносимостью глютена проверять состав продуктов в каталоге.

> **Важно:** данные в приложении носят справочный характер и не заменяют консультацию врача и внимательную проверку состава на упаковке производителя.

---

## Команда проекта

* **Умнов А. В.**
* **Фейлинг А. П.**
* **Ферулева Т. И.**

---

## Что работает

- Регистрация и вход по логину и паролю. Пароли хранятся в виде хешей.
- Каталог из 25 продуктов с автоматическим определением статуса по составу: `безопасно`, `возможны следы`, `содержит глютен`, `не проверен`.

## В планах

- Профиль с личными непереносимостями и предупреждениями по составу.
- Добавление и редактирование собственных продуктов, оценки и отзывы.
- Поиск рецептов по названию и ингредиентам, подбор по имеющимся продуктам, список недостающих ингредиентов и общий список покупок.
- Распознавание состава по фото с ручной правкой текста и подсветкой ингредиентов.

---

## Технологический стек

* **Backend:** Python, Flask, Flask-Login, SQLAlchemy
* **База данных:** SQLite для локального запуска, PostgreSQL при настройке `DATABASE_URL`
* **Frontend:** Jinja2, HTML/CSS, Bootstrap
* **Тестирование:** `pytest` (вынесено в отдельный модуль/проект)
* **Стиль кода:** PEP 8

---

## Структура репозитория

```text
gluten-free-app/
├── GlutenApp/              # Основное веб-приложение (маршруты, модели, логика, шаблоны)
│   ├── static/             # Стили
│   └── templates/          # HTML-шаблоны Jinja2
├── tests/                  # Отдельный проект для модульных и интеграционных тестов
├── schema.sql              # Схема таблиц PostgreSQL
├── seed.sql                # Начальное заполнение справочника (ингредиенты, продукты, рецепты)
├── requirements.txt        # Зависимости Python
├── .env.example             # Шаблон локальных настроек
├── .gitignore
└── README.md
```

## Готовая сборка для Windows x64

Скачайте [готовый ZIP из GitHub Releases](https://github.com/mojique69/gluten-free-app/releases/latest/download/GlutenFreeApp-Windows-x64.zip).

Распакуйте архив `GlutenFreeApp-Windows-x64.zip` и дважды щёлкните `GlutenFreeApp.exe`. Сайт откроется в браузере. Если вкладка не открылась, скопируйте адрес из окна программы. Закройте это окно, чтобы остановить сайт.

Сборка включает Python и SQLite. На первом запуске она создаёт готовый каталог в `%LOCALAPPDATA%\GlutenFreeApp`. В этой папке сохраняются локальные аккаунты между запусками.

### Как собрать архив

Для нового выпуска на GitHub запустите **Выпуск сборки Windows x64** во вкладке **Actions** на ветке `main`.

Подготовьте окружение Python x64 с зависимостями проекта по инструкции ниже. Затем выполните в PowerShell из корня репозитория:

```powershell
.\.venv\Scripts\python.exe -m pip install "pyinstaller>=6.16,<7" "waitress>=3.0.2,<4"
.\.venv\Scripts\python.exe build_windows.py
```

Готовый архив появится в `dist/GlutenFreeApp-Windows-x64.zip`.

## Локальный запуск на Windows из исходников

### Окружение Python

Установите Python 3.14. Выполните команды из корня репозитория в PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Каждый участник создаёт своё окружение на своём компьютере.

### База данных по умолчанию

При первом запуске приложение создаёт файл `GlutenApp/instance/gluten_free_local.sqlite3` и заполняет каталог из `seed.sql`. Если в корневом `.env` уже указан `DATABASE_URL`, закомментируйте эту строку для запуска с SQLite. Если переменная задана в Windows, удалите её из окружения, из которого запускается приложение.

### Visual Studio

1. В Visual Studio Installer добавьте **Python development**.
2. Откройте `GlutenApp.sln`. В разделе **Python Environments → Add Environment → Existing environment** выберите созданное окружение `.venv` с интерпретатором `.venv\Scripts\python.exe` и сделайте его активным для проекта.
3. Нажмите **Ctrl+F5**. Откройте [localhost:5000](http://localhost:5000/) и проверьте, что в [каталоге](http://localhost:5000/catalog) есть продукты.

### VS Code или PowerShell

Откройте корень проекта и выполните в терминале:

```powershell
.\.venv\Scripts\python.exe GlutenApp\app.py
```

Откройте [localhost:5000](http://localhost:5000/).

### PostgreSQL по желанию

Установите PostgreSQL с клиентскими утилитами, запустите службу и добавьте каталог `bin` PostgreSQL в `PATH`. Создайте пустую базу и загрузите каталог:

```powershell
createdb -h localhost -p 5432 -U postgres gluten_free_app
psql -h localhost -p 5432 -U postgres -d gluten_free_app -v ON_ERROR_STOP=1 --single-transaction -f schema.sql
psql -h localhost -p 5432 -U postgres -d gluten_free_app -v ON_ERROR_STOP=1 --single-transaction -c "SET client_encoding TO 'UTF8'" -f seed.sql
```

Запускайте `schema.sql` только на новой пустой базе. Скрипт удаляет существующие таблицы проекта.

Создайте `.env` в корне проекта из `.env.example` или отредактируйте существующий файл. Раскомментируйте `DATABASE_URL` и укажите параметры своей базы. Если в пароле есть спецсимволы, закодируйте их для URL (например, `@` как `%40`). Для `SECRET_KEY` сгенерируйте своё значение:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

### Тесты

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Тесты проверяют расчёт статусов, подбор ингредиентов, запуск каталога и регистрацию с локальной SQLite.
