_ENTRY = {"what": "What it is.", "why_it_matters": "Why it matters.", "watch_out": None}


def explained_figure(ticker: str, source: str, name: str, period_type: str) -> dict:
    return {
        "address": {"company": ticker, "source": source, "name": name, "period_type": period_type},
        "label": name,
        "unit": "USD",
        "entry": _ENTRY,
        "formula": None,
        "history": None,
        "peers": [],
    }


def explanation_list(kind: str) -> dict:
    return {"kind": kind, "entries": [], "more": 0}
