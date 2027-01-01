import pytest

from app.models import Clinic
from app.models.enums import BudgetTier, ComplexityLevel, Specialty, TreatmentCategory
from app.services.embeddings import HashingEmbedder
from app.services.geo import haversine_km
from app.services.matching_engine import (
    WEIGHTS,
    CaseNeeds,
    PatientContext,
    budget_alignment,
    score_candidates,
)


def _clinic(name: str, **overrides) -> Clinic:
    defaults = dict(
        clinic_name=name,
        dentist_name=f"Dr. {name}",
        city="İstanbul",
        district="Kadıköy",
        latitude=40.99,
        longitude=29.03,
        primary_specialty=Specialty.general,
        sub_specialties=[],
        years_experience=10,
        procedures=[],
        equipment=[],
        price_tier=BudgetTier.standard,
    )
    return Clinic(**{**defaults, **overrides})


ORTHO_CASE = CaseNeeds(
    categories=(TreatmentCategory.orthodontics,),
    procedure_codes=("clear_aligners", "retainer"),
    complexity=ComplexityLevel.moderate,
)
PATIENT = PatientContext(budget_tier=BudgetTier.standard, city="İstanbul")


def test_weights_sum_to_one():
    assert sum(WEIGHTS.values()) == pytest.approx(1.0)
    assert WEIGHTS == {"semantic": 0.45, "specialty": 0.30, "expertise": 0.15, "fit": 0.10}


def test_score_is_the_weighted_sum_of_the_breakdown():
    clinic = _clinic(
        "Orto",
        primary_specialty=Specialty.orthodontics,
        procedures=[{"code": "clear_aligners"}, {"code": "retainer"}],
        equipment=["intraoral_scanner", "cbct_3d"],
    )
    [match] = score_candidates([(clinic, 0.4)], ORTHO_CASE, PATIENT)

    assert match.breakdown["semantic"] == 1.0
    assert match.breakdown["specialty"] == 1.0
    assert match.breakdown["expertise"] == 1.0
    expected = sum(WEIGHTS[k] * v for k, v in match.breakdown.items())
    assert match.score == pytest.approx(expected)
    assert match.match_percent == round(expected * 100)


def test_specialist_outranks_generalist_at_equal_similarity():
    specialist = _clinic(
        "Uzman",
        primary_specialty=Specialty.orthodontics,
        procedures=[{"code": "clear_aligners"}, {"code": "retainer"}],
    )
    generalist = _clinic("Genel", procedures=[{"code": "scaling_polish"}])

    ranked = score_candidates([(generalist, 0.5), (specialist, 0.5)], ORTHO_CASE, PATIENT)

    assert [m.clinic.clinic_name for m in ranked] == ["Uzman", "Genel"]
    assert ranked[0].breakdown["specialty"] == 1.0
    assert ranked[1].breakdown["specialty"] == 0.0


def test_sub_specialty_earns_partial_credit():
    primary = _clinic("Ana", primary_specialty=Specialty.orthodontics)
    secondary = _clinic("Yan", sub_specialties=[Specialty.orthodontics])
    ranked = score_candidates([(primary, 0.5), (secondary, 0.5)], ORTHO_CASE, PATIENT)
    assert ranked[0].clinic.clinic_name == "Ana"
    assert ranked[0].breakdown["specialty"] == 0.5
    assert ranked[1].breakdown["specialty"] == 0.35


def test_semantic_similarity_breaks_ties_between_equal_profiles():
    a = _clinic("A", primary_specialty=Specialty.orthodontics)
    b = _clinic("B", primary_specialty=Specialty.orthodontics)
    ranked = score_candidates([(a, 0.2), (b, 0.6)], ORTHO_CASE, PATIENT)
    assert [m.clinic.clinic_name for m in ranked] == ["B", "A"]
    assert ranked[1].breakdown["semantic"] == pytest.approx(1 / 3, abs=1e-3)


def test_budget_and_distance_feed_the_fit_score():
    near = _clinic("Yakın")
    far_premium = _clinic(
        "Uzak", city="Antalya", latitude=36.88, longitude=30.70, price_tier=BudgetTier.premium
    )
    economy_patient = PatientContext(budget_tier=BudgetTier.economy, city="İstanbul")

    ranked = score_candidates([(near, 0.5), (far_premium, 0.5)], ORTHO_CASE, economy_patient)

    assert ranked[0].clinic.clinic_name == "Yakın"
    assert ranked[0].breakdown["fit"] > ranked[1].breakdown["fit"]
    assert ranked[0].distance_km < 10
    assert ranked[1].distance_km == pytest.approx(480, abs=30)


def test_complex_cases_demand_more_experience():
    junior = _clinic("Genç", years_experience=5)
    low = CaseNeeds((TreatmentCategory.hygiene,), ("scaling_polish",), ComplexityLevel.low)
    hard = CaseNeeds((TreatmentCategory.hygiene,), ("scaling_polish",), ComplexityLevel.complex)

    [easy_match] = score_candidates([(junior, 0.5)], low, PATIENT)
    [hard_match] = score_candidates([(junior, 0.5)], hard, PATIENT)

    assert easy_match.breakdown["expertise"] == 1.0
    assert hard_match.breakdown["expertise"] == pytest.approx(5 / 15, abs=1e-3)


def test_rationale_explains_the_ranking():
    clinic = _clinic(
        "Orto",
        primary_specialty=Specialty.orthodontics,
        years_experience=11,
        procedures=[{"code": "clear_aligners"}, {"code": "retainer"}],
        equipment=["intraoral_scanner", "sedation"],
    )
    anxious = PatientContext(budget_tier=BudgetTier.standard, city="İstanbul", anxiety_level=5)
    [match] = score_candidates([(clinic, 0.5)], ORTHO_CASE, anxious)

    assert match.summary.startswith(f"%{match.match_percent} eşleşme — Uzmanlık: Ortodonti")
    assert "Önerilen 2 işlemin tamamını yapıyor" in match.reasons
    assert "11 yıl deneyim" in match.reasons
    assert "Bütçe tercihinizle uyumlu" in match.reasons
    assert any("sedasyon" in r for r in match.reasons)


def test_budget_alignment_levels():
    assert budget_alignment(BudgetTier.economy, BudgetTier.economy) == "aligned"
    assert budget_alignment(BudgetTier.economy, BudgetTier.standard) == "near"
    assert budget_alignment(BudgetTier.economy, BudgetTier.premium) == "mismatch"


def test_haversine_matches_known_distance():
    istanbul, ankara = (41.0082, 28.9784), (39.9334, 32.8597)
    assert haversine_km(istanbul, ankara) == pytest.approx(350, abs=10)


def test_hashing_embedder_is_deterministic_and_normalised():
    embedder = HashingEmbedder(256)
    a = embedder.embed_sync("Ön dişlerde çapraşıklık, şeffaf plak tedavisi")
    b = embedder.embed_sync("Ön dişlerde çapraşıklık, şeffaf plak tedavisi")
    assert a == b
    assert sum(v * v for v in a) == pytest.approx(1.0)
    assert embedder.embed_sync("") == [0.0] * 256


def test_hashing_embedder_ranks_related_text_closer():
    embedder = HashingEmbedder(1536)

    def cosine(x: str, y: str) -> float:
        return sum(
            p * q for p, q in zip(embedder.embed_sync(x), embedder.embed_sync(y), strict=True)
        )

    query = "Alt ön dişlerde çapraşıklık var, şeffaf plak istiyorum"
    ortho = "Çapraşıklık ve diş sıkışıklığında şeffaf plak ve sabit tel tedavisi"
    implant = "Eksik dişlerde implant, kemik grefti ve cerrahi çekim"
    assert cosine(query, ortho) > cosine(query, implant)


async def test_matches_endpoint_ranks_orthodontists_first_for_crowding(
    upload, client, patient_headers
):
    report = (await upload("crowding_discoloration", complaint="Dişlerim çapraşık")).json()
    response = await client.get(
        f"/api/v1/reports/{report['id']}/matches?limit=5", headers=patient_headers
    )
    assert response.status_code == 200
    matches = response.json()

    assert len(matches) == 5
    percents = [m["match_percent"] for m in matches]
    assert percents == sorted(percents, reverse=True)
    assert matches[0]["clinic"]["primary_specialty"] == "orthodontics"
    assert matches[0]["summary"].startswith(f"%{matches[0]['match_percent']} eşleşme")
    assert matches[0]["reasons"]
    assert set(matches[0]["breakdown"]) == {"semantic", "specialty", "expertise", "fit"}


async def test_matches_differ_by_case(upload, client, patient_headers):
    async def top_specialties(case: str) -> set[str]:
        report = (await upload(case)).json()
        matches = await client.get(
            f"/api/v1/reports/{report['id']}/matches?limit=3", headers=patient_headers
        )
        return {m["clinic"]["primary_specialty"] for m in matches.json()}

    assert await top_specialties("chipped_anterior") <= {"cosmetic", "prosthodontics"}
    assert "periodontology" in await top_specialties("recession_missing")
