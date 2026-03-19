import json

from django import template
from django.utils.html import escape

register = template.Library()


@register.filter
def tojson(value: object) -> str:
    """Encode a value as a JSON string for use in Alpine x-show expressions.

    Returns a plain string — Django auto-escapes " to &quot; so the value is
    safe inside a double-quoted HTML attribute. The browser decodes entities
    before Alpine evaluates the expression.
    """
    return json.dumps(str(value) if value else "")


@register.simple_tag
def vote_row_json(pv):
    """Serialise a PoliticianVote + its division as an HTML-safe JSON string
    suitable for a data-* attribute.  Single-quotes are escaped so the value
    can be used in either quote style; the result is NOT marked safe so Django
    will HTML-escape the outer double-quotes too.
    """
    d = pv.division
    payload = {
        "date": str(d.date),
        "subject": d.subject,
        "debate": d.debate_name,
        "vote": pv.get_vote_display(),
        "voteCode": pv.vote,
        "ta": d.tally_ta,
        "nil": d.tally_nil,
        "staon": d.tally_staon,
        "outcome": d.outcome,
        "tellers": d.tellers,
        "house": d.house_show_as,
        "debateUri": d.debate_uri,
        "isBill": d.is_bill,
    }
    # json.dumps produces valid JSON; escape() HTML-encodes it for data attributes
    return escape(json.dumps(payload, ensure_ascii=False))


@register.filter
def dict_get(d, key):
    """Look up a key in a dict — useful when the key is a variable."""
    return d.get(key)
