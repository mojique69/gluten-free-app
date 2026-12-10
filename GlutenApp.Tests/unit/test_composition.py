from types import SimpleNamespace

from composition import check_composition
from status import CONTAINS, TRACES, UNVERIFIED


def test_composition_keeps_unknown_fragments_and_identifies_gluten_and_intolerance():
    flour = SimpleNamespace(id=1, name='пшеничная мука', gluten_status=CONTAINS)
    ingredients, status = check_composition('Состав: МУКА ПШЕНИЧНАЯ (добавка X).', [flour], [flour])

    assert status == CONTAINS
    assert ingredients[0].status == CONTAINS
    assert ingredients[0].intolerance
    assert ingredients[1].status == UNVERIFIED


def test_precautionary_label_reports_traces():
    wheat = SimpleNamespace(id=1, name='пшеница', gluten_status=CONTAINS)
    _ingredients, status = check_composition('Может содержать следы пшеницы.', [wheat])
    assert status == TRACES
