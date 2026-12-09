"""Проверка фрагментов состава по справочнику ингредиентов."""
import re
from dataclasses import dataclass

from status import CONTAINS, SAFE, TRACES, UNVERIFIED, compute_status


_DELIMITER = re.compile(
    r'(?P<trace>\b(?:мож(?:ет|ут)\s+содержать(?:\s+следы)?|(?:возможны\s+)?следы|'
    r'may\s+contain(?:\s+traces?\s+of)?)\b\s*[:：]?)'
    r'|(?P<end>\b(?:состав|ingredients)\s*[:：]|[;!?]|(?<!\d)\.|\.(?!\d)|\Z)'
    r'|(?P<open>\(|\[)|(?P<close>\)|\])'
    r'|(?<!\d),|,(?!\d)|\n|\b(?:и/или|and/or|и|или|and|or)\b',
    re.IGNORECASE,
)
_GLUTEN_FREE_CLAIM = re.compile(
    r'\b(?:без\s+(?:глютена|клейковины)|(?:продукт\s+)?не\s+содержит\s+'
    r'(?:следов\s+)?(?:глютен(?:а)?|клейковин[уы])|глютен(?:а)?\s+(?:не\s+содержит|отсутствует)|'
    r'gluten[-\s]free|(?:no|does\s+not\s+contain)\s+gluten)\b'
)
_QUANTITY = re.compile(r'\d+(?:[.,]\d+)?\s*(?:%|мг|кг|г|мл|л)?', re.IGNORECASE)
_PERCENT_SUFFIX = re.compile(r'\s*\d+(?:[.,]\d+)?\s*%$')
_FLOUR_GRADE = re.compile(r'\s+(?:в/с|высшего сорта)$')

_ALIASES = {
    'мука пшеничная': 'пшеничная мука',
    'мука ржаная': 'ржаная мука',
    'мука рисовая': 'рисовая мука',
    'мука кукурузная': 'кукурузная мука',
    'мука овсяная': 'овсяная мука',
    'солод ячменный': 'ячменный солод',
    'пшеницы': 'пшеница',
    'пшеницу': 'пшеница',
    'ячменя': 'ячмень',
    'ржи': 'рожь',
    'молока': 'молоко',
    'молоком': 'молоко',
    'соль йодированная': 'соль',
    'соль иодированная': 'соль',
    'йодированная соль': 'соль',
    'иодированная соль': 'соль',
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
    'milk': 'молоко',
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


def _name_pattern(names):
    if not names:
        return None
    names = names | {alias for alias, canonical in _ALIASES.items() if canonical in names}
    alternatives = '|'.join(re.escape(name) for name in sorted(names))
    return re.compile(rf'\b(?:{alternatives})\b')


def _fragments(text):
    """Сохраняет область предупреждения о следах до конца предложения или скобок."""
    start = 0
    depth = 0
    trace_depth = None
    pending_warning = ''
    for delimiter in _DELIMITER.finditer(text):
        fragment = text[start:delimiter.start()].strip(' \t\r:：-–—\\/«»"')
        if fragment and not _QUANTITY.fullmatch(fragment):
            yield fragment, trace_depth is not None
            pending_warning = ''
        start = delimiter.end()

        kind = delimiter.lastgroup
        if kind == 'open':
            depth += 1
        elif kind == 'close':
            depth = max(0, depth - 1)

        if kind == 'end' or (trace_depth is not None and depth < trace_depth):
            if pending_warning:
                yield pending_warning, True
            trace_depth = None
            pending_warning = ''
        elif kind == 'trace':
            trace_depth = depth
            pending_warning = delimiter.group().strip()


@dataclass(frozen=True)
class CheckedIngredient:
    text: str
    status: str
    intolerance: bool


def check_composition(text, ingredients, intolerances=()):
    known = {_normalize(ingredient.name): ingredient for ingredient in ingredients}
    intolerance_ids = {ingredient.id for ingredient in intolerances}
    gluten_names = _name_pattern({
        name for name, ingredient in known.items() if ingredient.gluten_status == CONTAINS
    })
    intolerance_names = _name_pattern({
        name for name, ingredient in known.items() if ingredient.id in intolerance_ids
    })
    checked = []
    statuses = []

    for fragment, is_trace in _fragments(text):
        name = _GLUTEN_FREE_CLAIM.sub('', _normalize(fragment)).strip()
        if not name:
            continue
        name = _PERCENT_SUFFIX.sub('', name)
        if 'мука' in name.split():
            name = _FLOUR_GRADE.sub('', name)

        canonical = _ALIASES.get(name, name)
        ingredient = known.get(canonical)
        status = ingredient.gluten_status if ingredient else UNVERIFIED
        if (canonical in _GLUTEN_TERMS or _GLUTEN_STEMS.search(name)
                or (gluten_names and gluten_names.search(name))):
            status = CONTAINS
        if is_trace and status == CONTAINS:
            status = TRACES

        intolerance = bool(intolerance_names and intolerance_names.search(name))
        checked.append(CheckedIngredient(fragment, status, intolerance))
        if not is_trace or status != SAFE:
            statuses.append(status)

    return checked, compute_status(statuses)
