import hashlib
import json


def normalize_text(value: str) -> str:
    return " ".join(value.strip().lower().split())


def route_cache_key(start: dict, finish: dict, options: dict) -> str:
    payload = {
        "start": {k: start[k] for k in sorted(start)},
        "finish": {k: finish[k] for k in sorted(finish)},
        "options": {k: options[k] for k in sorted(options)},
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def location_cache_key(query: str, provider: str) -> str:
    normalized = normalize_text(query)
    raw = f"{provider}:{normalized}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

