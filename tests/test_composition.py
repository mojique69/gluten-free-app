from types import SimpleNamespace

import pytest

from composition import check_composition
from status import CONTAINS, SAFE, TRACES, UNVERIFIED


@pytest.fixture
def catalog():
    data = [
        ('рис', SAFE),
        ('соль', SAFE),
        ('молоко', SAFE),
        ('пшеница', CONTAINS),
        ('ячмень', CONTAINS),
        ('рожь', CONTAINS),
        ('рисовая мука', SAFE),
        ('пшеничная мука', CONTAINS),
        ('перловая крупа', CONTAINS),
    ]
    return [
        SimpleNamespace(id=index, name=name, gluten_status=status)
        for index, (name, status) in enumerate(data)
    ]


def test_composition_keeps_unknown_fragments_and_identifies_gluten_and_intolerance():
    flour = SimpleNamespace(id=1, name='пшеничная мука', gluten_status=CONTAINS)
    ingredients, status = check_composition('Состав: МУКА ПШЕНИЧНАЯ (добавка X).', [flour], [flour])

    assert status == CONTAINS
    assert ingredients[0].status == CONTAINS
    assert ingredients[0].intolerance
    assert ingredients[1].status == UNVERIFIED


@pytest.mark.parametrize('text', [
    'Состав: рис, соль. Может содержать следы пшеницы, ячменя и ржи.',
    'рис, соль может содержать следы пшеницы,\nячменя, ржи',
    'рис (возможны следы пшеницы, ячменя и ржи), соль',
    'Ingredients: rice, salt. May contain traces of wheat, barley and rye.',
])
def test_precautionary_label_reports_traces_for_the_full_list(text, catalog):
    entries, status = check_composition(text, catalog)

    assert status == TRACES
    assert [entry.status for entry in entries].count(TRACES) == 3
    assert [entry.status for entry in entries].count(SAFE) == 2


@pytest.mark.parametrize('text', [
    'Может содержать следы пшеницы.\nСостав: рис, ячмень.',
    'рис (может содержать следы пшеницы), ячмень',
    'рис, пшеничная мука в/с. Может содержать следы ячменя.',
])
def test_ingredient_outside_precautionary_list_reports_gluten(text, catalog):
    entries, status = check_composition(text, catalog)

    assert status == CONTAINS
    assert [entry.status for entry in entries].count(CONTAINS) == 1
    assert [entry.status for entry in entries].count(TRACES) == 1


@pytest.mark.parametrize(('text', 'expected'), [
    ('рис, глютен не содержит', SAFE),
    ('рис, соль без глютена', SAFE),
    ('Ingredients: rice. Gluten-free.', SAFE),
    ('Не содержит глютена.', UNVERIFIED),
    ('Без глютена. Состав: рис с неизвестной добавкой', UNVERIFIED),
    ('Не содержит глютена. Состав: ячмень', CONTAINS),
    ('без глютена ячмень', CONTAINS),
    ('рис. Может содержать следы', UNVERIFIED),
    ('Может содержать следы молока.', UNVERIFIED),
    ('рис с неизвестной добавкой', UNVERIFIED),
    ('рисовая мука 98,5%, соль йодированная', SAFE),
    ('перловая крупа дробленая', CONTAINS),
])
def test_check_composition_keeps_unknown_and_explicit_gluten(text, expected, catalog):
    _entries, status = check_composition(text, catalog)

    assert status == expected


def test_precautionary_milk_matches_personal_intolerance(catalog):
    milk = next(item for item in catalog if item.name == 'молоко')
    entries, status = check_composition('рис. Может содержать следы молока', catalog, [milk])

    assert status == SAFE
    assert entries[1].intolerance
