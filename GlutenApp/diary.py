"""Дневник питания и самочувствия с недельной статистикой и поиском триггеров."""
from collections import Counter
from datetime import date, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from auth import check_csrf_token
from extensions import db
import models

bp = Blueprint('diary', __name__)
bp.before_request(check_csrf_token)

FEELING_LABELS = {
    'good': ('Хорошо', 'success'),
    'normal': ('Нормально', 'warning'),
    'bad': ('Плохо', 'danger'),
}

@bp.route('/diary', methods=['GET', 'POST'])
@login_required
def index():
    if request.method == 'POST':
        target = request.form.get('target', '')
        feeling = request.form.get('feeling', '')
        note = request.form.get('note', '').strip()[:255]
        raw_date = request.form.get('eaten_date', '')

        if feeling not in FEELING_LABELS:
            flash('Выберите оценку самочувствия.', 'warning')
            return redirect(url_for('diary.index'))

        try:
            eaten_date = date.fromisoformat(raw_date) if raw_date else date.today()
        except ValueError:
            eaten_date = date.today()

        product_id = None
        recipe_id = None
        if target.startswith('product:'):
            product_id = int(target.split(':', 1)[1])
        elif target.startswith('recipe:'):
            recipe_id = int(target.split(':', 1)[1])
        else:
            flash('Выберите продукт или рецепт из списка.', 'warning')
            return redirect(url_for('diary.index'))

        db.session.add(models.FoodDiaryEntry(
            user_id=current_user.id,
            product_id=product_id,
            recipe_id=recipe_id,
            feeling=feeling,
            note=note or None,
            eaten_date=eaten_date,
        ))
        db.session.commit()
        flash('Запись добавлена в дневник.', 'success')
        return redirect(url_for('diary.index'))

    products = models.Product.query.filter(
        (models.Product.user_id.is_(None)) | (models.Product.user_id == current_user.id)
    ).order_by(models.Product.name).all()
    recipes = models.Recipe.query.order_by(models.Recipe.title).all()

    entries = (
        models.FoodDiaryEntry.query
        .filter_by(user_id=current_user.id)
        .order_by(models.FoodDiaryEntry.eaten_date.desc(), models.FoodDiaryEntry.id.desc())
        .all()
    )

    # Топ продуктов и рецептов, после которых было «плохо»
    bad_counter = Counter()
    for entry in entries:
        if entry.feeling == 'bad':
            if entry.product:
                bad_counter[f'Продукт: {entry.product.name}'] += 1
            elif entry.recipe:
                bad_counter[f'Рецепт: {entry.recipe.title}'] += 1
    worst_items = bad_counter.most_common(5)

    # Недельная статистика (последние 7 дней)
    today = date.today()
    week_days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    week_start = week_days[0]
    week_entries = [e for e in entries if e.eaten_date >= week_start]

    week_totals = {
        'good': sum(1 for e in week_entries if e.feeling == 'good'),
        'normal': sum(1 for e in week_entries if e.feeling == 'normal'),
        'bad': sum(1 for e in week_entries if e.feeling == 'bad'),
    }

    chart_labels = [d.strftime('%d.%m') for d in week_days]
    chart_good = [sum(1 for e in week_entries if e.eaten_date == d and e.feeling == 'good') for d in week_days]
    chart_normal = [sum(1 for e in week_entries if e.eaten_date == d and e.feeling == 'normal') for d in week_days]
    chart_bad = [sum(1 for e in week_entries if e.eaten_date == d and e.feeling == 'bad') for d in week_days]

    return render_template(
        'diary.html',
        products=products,
        recipes=recipes,
        entries=entries,
        worst_items=worst_items,
        week_totals=week_totals,
        chart_labels=chart_labels,
        chart_good=chart_good,
        chart_normal=chart_normal,
        chart_bad=chart_bad,
        feeling_labels=FEELING_LABELS,
        today=today.isoformat(),
    )

