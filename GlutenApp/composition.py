"""Проверка фрагментов состава по справочнику ингредиентов."""
import re
from dataclasses import dataclass

from status import CONTAINS, TRACES, UNVERIFIED, compute_status


_HEADER = re.compile(r'^\s*(?:состав|ingredients)\s*[:：]\s*', re.IGNORECASE)
_SEPARATOR = re.compile(r'[,;\n()]')
_TRACE_PREFIX = re.compile(
    r'^(?:может содержать\s+(?:следы\s+)?|следы\s+|may contain\s+(?:traces of\s+)?)'
)
# Мусорные фрагменты: только цифры, проценты или 1 символ (например, "5%", "100 г", "\")
_NOISE_FRAGMENT = re.compile(r'^[\d\s.,%гмлкг/\\-]+$')

_ALIASES = {
    'мука пшеничная': 'пшеничная мука',
    'мука ржаная': 'ржаная мука',
    'мука рисовая': 'рисовая мука',
    'мука кукурузная': 'кукурузная мука',
    'мука овсяная': 'овсяная мука',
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
_GLUTEN_TERMS = {
    'пшеница', 'рожь', 'ячмень', 'солод', 'манка', 'манная крупа',
    'булгур', 'кускус', 'полба', 'спельта', 'тритикале',
    'глютен', 'глютена', 'gluten', 'пшеничный глютен', 'клейковина пшеничная',
}

# Явные глютеновые маркеры внутри длинных составных фраз
_GLUTEN_STEMS = re.compile(
    r'\b(пшеничн[а-я]*|пшениц[а-я]*|ржан[а-я]*|ячмен[а-я]*|глютен[а-я]*|'
    r'клейковин[а-я]*|солод[а-я]*|манк[а-я]*|манн[а-я]*|булгур[а-я]*|'
    r'кускус[а-я]*|полб[а-я]*|спельт[а-я]*|wheat|barley|rye|gluten|semolina|bulgur|couscous)\b'
)


def _normalize(text):
    return ' '.join(text.casefold().replace('ё', 'е').split())


def _find_ingredient(name: str, known: dict):
    """Ищет ингредиент: сначала точно, затем через синонимы, затем как подстроку внутри фразы."""
    canonical = _ALIASES.get(name, name)
    if canonical in known:
        return known[canonical]

    # Проверяем, не встречается ли один из синонимов внутри длинной фразы (например, "мука пшеничная в/с")
    for alias, target in _ALIASES.items():
        if re.search(rf'\b{re.escape(alias)}\b', name) and target in known:
            return known[target]

    # Ищем самый длинный известный ингредиент из БД, входящий в эту фразу (например, "соль" в "соль иодированная")
    matches = [
        ing for key, ing in known.items()
        if len(key) >= 3 and re.search(rf'\b{re.escape(key)}\b', name)
    ]
    if matches:
        return max(matches, key=lambda ing: len(ing.name))

    return None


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
        fragment = part.strip(' \t\r.:-\\/')
        if not fragment or len(fragment) < 2 or _NOISE_FRAGMENT.match(fragment):
            continue

        normalized = _normalize(fragment)
        trace = _TRACE_PREFIX.match(normalized)
        name = normalized[trace.end():].strip() if trace else normalized

        ingredient = _find_ingredient(name, known)
        status = ingredient.gluten_status if ingredient else UNVERIFIED

        if name in _GLUTEN_TERMS or _GLUTEN_STEMS.search(name):
            status = CONTAINS

        if trace:
            status = TRACES if status in (CONTAINS, TRACES) else UNVERIFIED

        intolerance = ingredient is not None and ingredient.id in intolerance_ids
        checked.append(CheckedIngredient(fragment, status, intolerance))

    return checked, compute_status(item.status for item in checked)
