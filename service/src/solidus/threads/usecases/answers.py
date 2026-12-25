def is_answered(run: dict) -> bool:
    if run["status"] == "budget_reached":
        return bool((run["result"] or "").strip())
    return run["status"] == "completed"
