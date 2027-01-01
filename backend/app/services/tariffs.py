import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.models.enums import ComplexityLevel, TreatmentCategory

TARIFF_PATH = Path(__file__).resolve().parent.parent / "data" / "dental_tariffs.json"


@dataclass(frozen=True)
class Procedure:
    code: str
    name: str
    category: TreatmentCategory
    unit: str
    min_price: int
    max_price: int
    visits_min: int
    visits_max: int
    weeks_min: int
    weeks_max: int


@dataclass(frozen=True)
class RuleItem:
    procedure: str
    quantity: int


@dataclass(frozen=True)
class TariffBook:
    version: str
    currency: str
    procedures: dict[str, Procedure]
    rules: dict[TreatmentCategory, dict[ComplexityLevel, tuple[RuleItem, ...]]]


def load_tariffs(path: Path = TARIFF_PATH) -> TariffBook:
    raw = json.loads(path.read_text(encoding="utf-8"))
    procedures = {
        p["code"]: Procedure(**{**p, "category": TreatmentCategory(p["category"])})
        for p in raw["procedures"]
    }
    rules = {
        TreatmentCategory(category): {
            ComplexityLevel(level): tuple(RuleItem(**item) for item in items)
            for level, items in by_level.items()
        }
        for category, by_level in raw["category_rules"].items()
    }
    for by_level in rules.values():
        for items in by_level.values():
            for item in items:
                if item.procedure not in procedures:
                    raise ValueError(f"tariff rule references unknown procedure {item.procedure}")
    return TariffBook(raw["version"], raw["currency"], procedures, rules)


@lru_cache
def get_tariffs() -> TariffBook:
    return load_tariffs()
