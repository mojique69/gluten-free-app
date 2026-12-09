"""Правила объединения количеств в списке покупок.

Автоматически конвертируются только единицы одной физической величины:
масса (мг/г/кг), объём (мл/л) и штуки. Несовместимые единицы
(например, граммы и штуки, граммы и столовые ложки) остаются отдельными строками.
"""
from decimal import Decimal

_UNIT_ALIASES = {
    'мг': 'мг', 'миллиграмм': 'мг', 'миллиграмма': 'мг', 'миллиграммов': 'мг',
    'г': 'г', 'гр': 'г', 'грамм': 'г', 'грамма': 'г', 'граммов': 'г',
    'кг': 'кг', 'килограмм': 'кг', 'килограмма': 'кг', 'килограммов': 'кг',
    'мл': 'мл', 'миллилитр': 'мл', 'миллилитра': 'мл', 'миллилитров': 'мл',
    'л': 'л', 'литр': 'л', 'литра': 'л', 'литров': 'л',
    'шт': 'шт.', 'шт.': 'шт.', 'штука': 'шт.', 'штуки': 'шт.', 'штук': 'шт.',
}

# Базовые единицы: грамм, миллилитр, штука.
_UNIT_FACTORS = {
    'мг': ('mass', Decimal('0.001')),
    'г': ('mass', Decimal('1')),
    'кг': ('mass', Decimal('1000')),
    'мл': ('volume', Decimal('1')),
    'л': ('volume', Decimal('1000')),
    'шт.': ('count', Decimal('1')),
}


def normalize_unit(unit):
    value = ' '.join((unit or '').casefold().split())
    return _UNIT_ALIASES.get(value, value)


def convert_amount(amount, from_unit, to_unit):
    """Конвертирует amount из from_unit в to_unit; None для разных размерностей."""
    source = normalize_unit(from_unit)
    target = normalize_unit(to_unit)
    if source == target:
        return Decimal(str(amount))
    source_info = _UNIT_FACTORS.get(source)
    target_info = _UNIT_FACTORS.get(target)
    if not source_info or not target_info or source_info[0] != target_info[0]:
        return None
    base_amount = Decimal(str(amount)) * source_info[1]
    return base_amount / target_info[1]
