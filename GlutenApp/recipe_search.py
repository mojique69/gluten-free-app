"""Нормализация поисковых запросов рецептов и словарь синонимов."""

# Каноническая группа слов для частых вариантов названия одного продукта.
_SYNONYM_GROUPS = (
    {'помидор', 'помидоры', 'помидора', 'помидоров', 'помидорами', 'помидоре',
     'томат', 'томаты', 'томата', 'томатов', 'томатами', 'томатах',
     'томатный', 'томатным', 'томатного', 'томатная', 'томатной', 'томатное', 'томатные', 'томатных'},
)


def search_variants(value):
    """Вернуть варианты поискового слова с учётом синонимов и окончаний."""
    term = ' '.join((value or '').casefold().split())
    if not term:
        return set()
    variants = {term}
    for group in _SYNONYM_GROUPS:
        if term in group:
            variants.update(group)
    return variants


def text_matches_query(text, query):
    """Ищет любой вариант запроса в тексте без учёта регистра."""
    normalized_text = ' '.join((text or '').casefold().split())
    return any(variant in normalized_text for variant in search_variants(query))
