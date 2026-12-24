from django import template

register = template.Library()


@register.filter
def format_text(value):
    if not value:
        return "NA"

    return str(value).replace("_", " ")


@register.filter
def na_if_missing(value, na):
    """`na` for None and empty text. A 0 is kept."""
    return na if value is None or value == "" else value
