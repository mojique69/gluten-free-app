from decimal import Decimal

from recipe_search import search_variants, text_matches_query
from shopping_units import convert_amount, normalize_unit


def test_tomato_words_are_synonyms():
    assert 'помидоры' in search_variants('томаты')
    assert 'томаты' in search_variants('помидоры')
    assert text_matches_query('Салат из помидоров и огурцов', 'томаты')
    assert text_matches_query('Макароны с томатным соусом', 'помидоры')


def test_only_compatible_units_are_converted():
    assert convert_amount(1000, 'г', 'кг') == 1
    assert convert_amount(1, 'кг', 'г') == 1000
    assert convert_amount(1500, 'мл', 'л') == 1.5
    assert convert_amount(1, 'мг', 'кг') == Decimal('0.000001')
    assert convert_amount(100, 'г', 'шт.') is None
    assert convert_amount(1, 'ст. л.', 'мл') is None
    assert normalize_unit('ШТ') == 'шт.'
