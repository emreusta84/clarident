from collections.abc import Iterable

from app.models.enums import ComplexityLevel, TreatmentCategory
from app.schemas.assessment import CostEstimate, CostItem
from app.services.tariffs import TariffBook, get_tariffs


def estimate_costs(
    categories: Iterable[TreatmentCategory],
    complexity: ComplexityLevel,
    tariffs: TariffBook | None = None,
) -> CostEstimate:
    """Map treatment categories to priced procedures using the tariff book only.

    The vision model never produces a number that ends up in the estimate: it picks
    categories and a complexity level, and every price, quantity and visit count below
    is looked up from the versioned tariff file.
    """
    tariffs = tariffs or get_tariffs()

    quantities: dict[str, int] = {}
    for category in dict.fromkeys(categories):
        for rule in tariffs.rules.get(category, {}).get(complexity, ()):
            quantities[rule.procedure] = quantities.get(rule.procedure, 0) + rule.quantity

    items = []
    for code, quantity in quantities.items():
        procedure = tariffs.procedures[code]
        items.append(
            CostItem(
                procedure_code=code,
                name=procedure.name,
                category=procedure.category,
                unit=procedure.unit,
                quantity=quantity,
                min_total=procedure.min_price * quantity,
                max_total=procedure.max_price * quantity,
                visits_min=procedure.visits_min,
                visits_max=procedure.visits_max,
            )
        )

    durations = [tariffs.procedures[code] for code in quantities]
    return CostEstimate(
        currency=tariffs.currency,
        tariff_version=tariffs.version,
        items=items,
        total_min=sum(i.min_total for i in items),
        total_max=sum(i.max_total for i in items),
        visits_min=sum(i.visits_min for i in items),
        visits_max=sum(i.visits_max for i in items),
        # Treatments overlap in practice, so the longest one bounds the plan.
        duration_weeks_min=max((p.weeks_min for p in durations), default=0),
        duration_weeks_max=max((p.weeks_max for p in durations), default=0),
    )
