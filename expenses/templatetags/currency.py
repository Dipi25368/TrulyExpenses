from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()

CURRENCY_SYMBOLS = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
}


@register.filter
def currency(value, currency_code="USD"):
    try:
        amount = Decimal(str(value))
        if not amount.is_finite():
            return ""
        amount = amount.quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return ""

    symbol = CURRENCY_SYMBOLS.get(currency_code)
    if symbol:
        return f"{symbol}{amount:,.2f}"
    return f"{currency_code} {amount:,.2f}"
