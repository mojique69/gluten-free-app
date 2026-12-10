# -*- coding: utf-8 -*-
from status import (CONTAINS, SAFE, TRACES, UNVERIFIED, compute_status,
                    intolerance_matches, match_recipe)


def test_all_safe():
    assert compute_status([SAFE, SAFE]) == SAFE


def test_contains_gluten_wins():
    assert compute_status([SAFE, TRACES, CONTAINS]) == CONTAINS


def test_traces():
    assert compute_status([SAFE, TRACES]) == TRACES


def test_empty_composition_is_unverified_not_safe():
    assert compute_status([]) == UNVERIFIED


def test_unknown_ingredient_is_unverified():
    assert compute_status([SAFE, SAFE], has_unknown=True) == UNVERIFIED


def test_unknown_status_value_is_unverified():
    assert compute_status([SAFE, 'что-то странное']) == UNVERIFIED


def test_gluten_is_conclusive_even_with_unknown():
    assert compute_status([CONTAINS], has_unknown=True) == CONTAINS


def test_intolerance_matches():
    assert intolerance_matches([1, 2, 3], [3, 5, 1]) == [1, 3]
    assert intolerance_matches([1, 2], []) == []


def test_match_recipe_partial():
    have, total, missing = match_recipe([1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 99])
    assert (have, total, missing) == (4, 6, [5, 6])


def test_match_recipe_all_present_and_none_present():
    assert match_recipe([1, 2], [1, 2, 3]) == (2, 2, [])
    assert match_recipe([1, 2], []) == (0, 2, [1, 2])
