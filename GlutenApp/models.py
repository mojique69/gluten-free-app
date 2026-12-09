# -*- coding: utf-8 -*-
"""Модели таблиц. PostgreSQL использует schema.sql, локальная SQLite создаётся из моделей."""
from flask_login import UserMixin

from extensions import db
from status import compute_status

# Связь «продукт - ингредиент» (M:N)
product_ingredients = db.Table(
    'product_ingredients',
    db.Column('product_id', db.Integer, db.ForeignKey('products.id', ondelete='CASCADE'), primary_key=True),
    db.Column('ingredient_id', db.Integer, db.ForeignKey('ingredients.id'), primary_key=True),
)

# Связь «пользователь - ингредиент, который он не переносит» (M:N)
user_intolerances = db.Table(
    'user_intolerances',
    db.Column('user_id', db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
    db.Column('ingredient_id', db.Integer, db.ForeignKey('ingredients.id', ondelete='CASCADE'), primary_key=True),
)


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    login = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    intolerances = db.relationship('Ingredient', secondary=user_intolerances)


class Ingredient(db.Model):
    __tablename__ = 'ingredients'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    gluten_status = db.Column(db.String(20), nullable=False)


class Product(db.Model):
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    # NULL для общего каталога, иначе id владельца личного продукта
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'))

    ingredients = db.relationship('Ingredient', secondary=product_ingredients, lazy='selectin')

    @property
    def status(self):
        """Статус вычисляется по составу и в БД не хранится."""
        return compute_status(i.gluten_status for i in self.ingredients)


class Recipe(db.Model):
    __tablename__ = 'recipes'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), unique=True, nullable=False)
    instructions = db.Column(db.Text, nullable=False)

    items = db.relationship('RecipeIngredient', cascade='all, delete-orphan', lazy='selectin')

    @property
    def status(self):
        return compute_status(item.ingredient.gluten_status for item in self.items)


class RecipeIngredient(db.Model):
    """Состав рецепта с количеством (связь M:N с дополнительными полями)."""
    __tablename__ = 'recipe_ingredients'
    recipe_id = db.Column(db.Integer, db.ForeignKey('recipes.id', ondelete='CASCADE'), primary_key=True)
    ingredient_id = db.Column(db.Integer, db.ForeignKey('ingredients.id'), primary_key=True)
    amount = db.Column(db.Numeric(8, 2), nullable=False)
    unit = db.Column(db.String(20), nullable=False)

    ingredient = db.relationship('Ingredient', lazy='joined')


class Review(db.Model):
    __tablename__ = 'reviews'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    rating = db.Column(db.SmallInteger, nullable=False)
    felt_worse = db.Column(db.Boolean, nullable=False, default=False)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    author = db.relationship('User', lazy='joined')

    __table_args__ = (db.UniqueConstraint('user_id', 'product_id'),)

class ShoppingListItem(db.Model):
    """Ингредиент в персональном списке покупок с суммированием количества."""
    __tablename__ = 'shopping_list_items'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    ingredient_id = db.Column(db.Integer, db.ForeignKey('ingredients.id', ondelete='CASCADE'), nullable=False)
    amount = db.Column(db.Numeric(12, 6), nullable=False, default=0)
    unit = db.Column(db.String(20), nullable=False, default='')
    ingredient = db.relationship('Ingredient', lazy='joined')
    __table_args__ = (db.UniqueConstraint('user_id', 'ingredient_id', 'unit', name='uq_shopping_user_ing_unit'),)


class FoodDiaryEntry(db.Model):
    """Запись в дневнике питания и самочувствия."""
    __tablename__ = 'food_diary_entries'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id', ondelete='CASCADE'), nullable=True)
    recipe_id = db.Column(db.Integer, db.ForeignKey('recipes.id', ondelete='CASCADE'), nullable=True)
    feeling = db.Column(db.String(20), nullable=False)  # 'good', 'normal', 'bad'
    note = db.Column(db.String(255), nullable=True)
    eaten_date = db.Column(db.Date, nullable=False)

    product = db.relationship('Product', lazy='joined')
    recipe = db.relationship('Recipe', lazy='joined')
