
"""Расчёт статусов и подбор рецептов. Модуль не зависит от Flask и БД,
поэтому его удобно тестировать. Его используют все три фичи."""

CONTAINS = 'содержит глютен'
TRACES = 'возможны следы'
SAFE = 'безопасно'
UNVERIFIED = 'не проверен'

_KNOWN = (CONTAINS, TRACES, SAFE)


STATUS_STYLE = {
    CONTAINS: ('danger',),
    TRACES: ('warning',),
    SAFE: ('success',),
    UNVERIFIED: ('secondary',),
}


def status_label(status):
    if status == SAFE:
        return 'В составе глютен не указан'
    return status.capitalize()


def compute_status(ingredient_statuses, has_unknown=False):
    """Статус продукта или рецепта по статусам его ингредиентов.

    Правила:
    1. Есть ингредиент с глютеном -> «содержит глютен» (это достоверно, даже если есть неизвестные).
    2. Состава нет, есть неизвестный ингредиент или неизвестное значение статуса -> «не проверен».
       Отсутствие данных никогда не считается безопасностью.
    3. Есть ингредиент с признаком «возможны следы» -> «возможны следы».
    4. Иначе -> «безопасно».
    """
    statuses = list(ingredient_statuses)
    if CONTAINS in statuses:
        return CONTAINS
    if not statuses or has_unknown or any(s not in _KNOWN for s in statuses):
        return UNVERIFIED
    if TRACES in statuses:
        return TRACES
    return SAFE


def intolerance_matches(ingredient_ids, user_intolerance_ids):
    """Ингредиенты из личного списка непереносимостей пользователя, найденные в составе."""
    return sorted(set(ingredient_ids) & set(user_intolerance_ids))


def match_recipe(recipe_ingredient_ids, have_ids):
    """Сколько ингредиентов рецепта есть у пользователя.

    Возвращает (есть, всего, список id недостающих ингредиентов).
    Для вывода «4 из 6» и списка недостающего.
    """
    need = set(recipe_ingredient_ids)
    have = need & set(have_ids)
    return len(have), len(need), sorted(need - have)
