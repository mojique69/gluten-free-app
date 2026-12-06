"""Проверка фрагментов состава по справочнику ингредиентов."""
import re
from dataclasses import dataclass

from status import CONTAINS, TRACES, UNVERIFIED, compute_status


_HEADER = re.compile(r'^\s*(?:состав|ingredients)\s*[:：]\s*', re.IGNORECASE)
_SEPARATOR = re.compile(r'[,;\n()]')
_TRACE_PREFIX = re.compile(r'^(?:может содержать\s+(?:следы\s+)?|следы\s+|may contain\s+(?:traces of\s+)?)')
_ALIASES = {
    'мука пшеничная': 'пшеничная мука',
    'мука ржаная': 'ржаная мука',
    'мука рисовая': 'рисовая мука',
    'солод ячменный': 'ячменный солод',
    'пшеницы': 'пшеница',
    'ячменя': 'ячмень',
    'ржи': 'рожь',
    'wheat': 'пшеница',
    'wheat flour': 'пшеничная мука',
    'barley': 'ячмень',
    'barley malt': 'ячменный солод',
    'rye': 'рожь',
    'rye flour': 'ржаная мука',
    'oats': 'овес',
    'rice': 'рис',
    'rice flour': 'рисовая мука',
    'sugar': 'сахар',
    'salt': 'соль',
    'water': 'вода',
}
_GLUTEN_TERMS = {'рожь', 'глютен', 'глютена', 'gluten', 'пшеничный глютен', 'клейковина пшеничная'}


def _normalize(text):
    return ' '.join(text.casefold().replace('ё', 'е').split())


@dataclass(frozen=True)
class CheckedIngredient:
    text: str
    status: str
    intolerance: bool


def check_composition(text, ingredients, intolerances=()):
    known = {_normalize(ingredient.name): ingredient for ingredient in ingredients}
    intolerance_ids = {ingredient.id for ingredient in intolerances}
    checked = []

    for part in _SEPARATOR.split(_HEADER.sub('', text, count=1)):
        fragment = part.strip(' \t\r.:-')
        if not fragment:
            continue
        normalized = _normalize(fragment)
        trace = _TRACE_PREFIX.match(normalized)
        name = normalized[trace.end():] if trace else normalized
        name = _ALIASES.get(name, name)
        ingredient = known.get(name)
        status = ingredient.gluten_status if ingredient else UNVERIFIED
        if name in _GLUTEN_TERMS:
            status = CONTAINS
        if trace:
            status = TRACES if status in (CONTAINS, TRACES) else UNVERIFIED
        intolerance = ingredient is not None and ingredient.id in intolerance_ids
        checked.append(CheckedIngredient(fragment, status, intolerance))

    return checked, compute_status(item.status for item in checked)
