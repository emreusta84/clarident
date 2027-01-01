import json
import math
from functools import lru_cache
from pathlib import Path

_CITIES_PATH = Path(__file__).resolve().parent.parent / "data" / "cities.json"


@lru_cache
def city_coordinates() -> dict[str, tuple[float, float]]:
    raw = json.loads(_CITIES_PATH.read_text(encoding="utf-8"))
    return {name: (lat, lon) for name, (lat, lon) in raw.items()}


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * 6371.0 * math.asin(math.sqrt(h))
