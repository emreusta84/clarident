import json

import pytest

from app.models.enums import ComplexityLevel, TreatmentCategory
from app.services.cost_estimator import estimate_costs
from app.services.tariffs import TARIFF_PATH, get_tariffs, load_tariffs

C = TreatmentCategory
L = ComplexityLevel


def test_single_category_uses_tariff_prices_verbatim():
    estimate = estimate_costs([C.veneers], L.moderate)
    veneer = get_tariffs().procedures["emax_veneer"]

    assert [i.procedure_code for i in estimate.items] == ["emax_veneer"]
    assert estimate.items[0].quantity == 4
    assert estimate.total_min == veneer.min_price * 4 == 48_000
    assert estimate.total_max == veneer.max_price * 4 == 88_000
    assert estimate.currency == "TRY"


def test_totals_are_the_sum_of_items():
    estimate = estimate_costs([C.orthodontics, C.whitening, C.hygiene], L.moderate)
    assert estimate.total_min == sum(i.min_total for i in estimate.items) == 93_000
    assert estimate.total_max == sum(i.max_total for i in estimate.items) == 206_500
    assert estimate.visits_min == 9
    assert estimate.visits_max == 17
    # Aligners run the longest, so they bound the plan duration.
    assert (estimate.duration_weeks_min, estimate.duration_weeks_max) == (26, 78)


def test_shared_procedure_is_merged_across_categories():
    estimate = estimate_costs([C.crowns, C.endodontic], L.moderate)
    crowns = [i for i in estimate.items if i.procedure_code == "zirconia_crown"]
    assert len(crowns) == 1
    assert crowns[0].quantity == 3


def test_complexity_changes_the_plan():
    low = estimate_costs([C.implant], L.low)
    complex_ = estimate_costs([C.implant], L.complex)
    assert complex_.total_min == 4 * low.total_min
    assert complex_.total_max > low.total_max


def test_duplicate_categories_are_counted_once():
    assert estimate_costs([C.hygiene, C.hygiene], L.low) == estimate_costs([C.hygiene], L.low)


def test_empty_input_yields_zero_estimate():
    estimate = estimate_costs([], L.low)
    assert estimate.items == []
    assert (estimate.total_min, estimate.total_max, estimate.visits_max) == (0, 0, 0)


def test_estimate_is_deterministic():
    args = ([C.periodontal, C.implant, C.hygiene], L.complex)
    assert estimate_costs(*args) == estimate_costs(*args)


@pytest.mark.parametrize("category", list(C))
@pytest.mark.parametrize("level", list(L))
def test_every_category_and_level_is_priced(category, level):
    estimate = estimate_costs([category], level)
    assert estimate.items
    assert 0 < estimate.total_min <= estimate.total_max


def test_tariff_file_rejects_dangling_rule(tmp_path):
    raw = json.loads(TARIFF_PATH.read_text(encoding="utf-8"))
    raw["category_rules"]["hygiene"]["low"] = [{"procedure": "does_not_exist", "quantity": 1}]
    path = tmp_path / "tariffs.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="does_not_exist"):
        load_tariffs(path)
