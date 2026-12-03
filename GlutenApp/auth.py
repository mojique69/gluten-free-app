# -*- coding: utf-8 -*-
"""Регистрация, вход и выход."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from models import User

bp = Blueprint('auth', __name__)


def _safe_next(target):
    """Разрешаем возвращаться только на страницы нашего сайта."""
    if target and target.startswith('/') and not target.startswith('//'):
        return target
    return None


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('catalog'))
    if request.method == 'POST':
        login = request.form.get('login', '').strip()
        password = request.form.get('password', '')
        error = None
        if not 3 <= len(login) <= 50:
            error = 'Логин должен быть от 3 до 50 символов.'
        elif len(password) < 6:
            error = 'Пароль должен быть не короче 6 символов.'
        elif User.query.filter_by(login=login).first():
            error = 'Такой логин уже занят.'
        if error:
            flash(error, 'danger')
        else:
            user = User(login=login, password_hash=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash('Регистрация прошла успешно.', 'success')
            return redirect(url_for('catalog'))
    return render_template('register.html')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('catalog'))
    if request.method == 'POST':
        login_value = request.form.get('login', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(login=login_value).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(_safe_next(request.args.get('next')) or url_for('catalog'))
        flash('Неверный логин или пароль.', 'danger')
    return render_template('login.html')


@bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из аккаунта.', 'info')
    return redirect(url_for('index'))
