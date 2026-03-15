from django.shortcuts import render

# --------------------------------------------------------------------------
# Fake in-memory data — replace with real models when ready
# --------------------------------------------------------------------------
POLITICIANS = [
    {"id": 1, "name": "Ada Lovelace",    "party": "Progressive",    "approval": 78},
    {"id": 2, "name": "Alan Turing",     "party": "Liberal",        "approval": 65},
    {"id": 3, "name": "Grace Hopper",    "party": "Independent",    "approval": 82},
    {"id": 4, "name": "Linus Torvalds",  "party": "Open Source",    "approval": 91},
    {"id": 5, "name": "Barbara Liskov",  "party": "Progressive",    "approval": 70},
]

PARTY_COLORS = {
    "Progressive":  "badge-primary",
    "Liberal":      "badge-secondary",
    "Independent":  "badge-accent",
    "Open Source":  "badge-success",
}


def _enrich(politicians):
    """Add badge CSS class to each politician dict."""
    for p in politicians:
        p["badge_class"] = PARTY_COLORS.get(p["party"], "badge-neutral")
    return politicians


def home(request):
    """Landing page — renders the shell; HTMX loads the list on page-load."""
    return render(request, "politician/home.html")


def politician_list(request):
    """
    HTMX partial — returns only the card grid.
    Supports ?party= filtering so the filter buttons work without a full reload.
    """
    party_filter = request.GET.get("party", "").strip()
    results = POLITICIANS

    if party_filter:
        results = [p for p in results if p["party"] == party_filter]

    parties = sorted({p["party"] for p in POLITICIANS})

    context = {
        "politicians": _enrich(results),
        "parties": parties,
        "active_party": party_filter,
    }
    return render(request, "politician/partials/politician_list.html", context)
