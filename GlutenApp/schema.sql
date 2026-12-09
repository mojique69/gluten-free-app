-- Схема БД приложения для людей на безглютеновой диете (PostgreSQL).
-- Запуск: psql -U postgres -d gluten_free_app -f schema.sql
-- Для тестов создайте отдельную БД (например, gluten_free_app_test)
-- и выполните этот же файл в ней.

SET client_encoding = 'UTF8';

DROP TABLE IF EXISTS shopping_list_items, reviews, recipe_ingredients, recipes, user_intolerances,
    product_ingredients, products, ingredients, users CASCADE;

-- Пользователи
CREATE TABLE users (
    id            SERIAL PRIMARY KEY,
    login         VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL
);

-- Справочник ингредиентов с признаком глютена
CREATE TABLE ingredients (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(100) NOT NULL UNIQUE,
    gluten_status VARCHAR(20)  NOT NULL
        CHECK (gluten_status IN ('содержит глютен', 'возможны следы', 'безопасно'))
);

-- Каталог продуктов: user_id IS NULL для общего каталога,
-- иначе это личный продукт пользователя
CREATE TABLE products (
    id      SERIAL PRIMARY KEY,
    name    VARCHAR(150) NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE
);
-- Название продукта в общем каталоге не повторяется
CREATE UNIQUE INDEX ux_products_base_name ON products (lower(name)) WHERE user_id IS NULL;
-- У одного пользователя не бывает двух личных продуктов с одним названием
CREATE UNIQUE INDEX ux_products_user_name ON products (user_id, lower(name)) WHERE user_id IS NOT NULL;

-- Состав продуктов (связь M:N)
CREATE TABLE product_ingredients (
    product_id    INTEGER NOT NULL REFERENCES products(id)    ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE RESTRICT,
    PRIMARY KEY (product_id, ingredient_id)
);
CREATE INDEX ix_product_ingredients_ingredient ON product_ingredients (ingredient_id);

-- Личные непереносимости пользователей (связь M:N)
CREATE TABLE user_intolerances (
    user_id       INTEGER NOT NULL REFERENCES users(id)       ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, ingredient_id)
);

-- Рецепты
CREATE TABLE recipes (
    id           SERIAL PRIMARY KEY,
    title        VARCHAR(150) NOT NULL UNIQUE,
    instructions TEXT         NOT NULL
);

-- Состав рецептов с количеством (связь M:N)
CREATE TABLE recipe_ingredients (
    recipe_id     INTEGER NOT NULL REFERENCES recipes(id)     ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE RESTRICT,
    amount        NUMERIC(8, 2) NOT NULL CHECK (amount > 0),
    unit          VARCHAR(20)   NOT NULL,
    PRIMARY KEY (recipe_id, ingredient_id)
);
CREATE INDEX ix_recipe_ingredients_ingredient ON recipe_ingredients (ingredient_id);

-- Персональный список покупок: одна позиция на ингредиент и единицу измерения.
-- Совместимые единицы (г/кг, мл/л) приложение приводит к единице существующей строки.
-- Несовместимые единицы хранятся отдельно (например, 100 г и 2 шт.).
CREATE TABLE shopping_list_items (
    id            SERIAL PRIMARY KEY,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    amount        NUMERIC(12, 6) NOT NULL DEFAULT 0,
    unit          VARCHAR(20) NOT NULL DEFAULT '',
    CONSTRAINT uq_shopping_user_ing_unit UNIQUE (user_id, ingredient_id, unit)
);
CREATE INDEX ix_shopping_list_user ON shopping_list_items (user_id);

-- Отзывы пользователей о продуктах
CREATE TABLE reviews (
    id         SERIAL PRIMARY KEY,
    user_id    INTEGER  NOT NULL REFERENCES users(id)    ON DELETE CASCADE,
    product_id INTEGER  NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    rating     SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    felt_worse BOOLEAN  NOT NULL DEFAULT FALSE,
    comment    TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, product_id)
);
CREATE INDEX ix_reviews_product ON reviews (product_id);
