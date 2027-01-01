CLINIC = {
    "dentist_name": "Dr. Test Hekim",
    "clinic_name": "Test Kliniği",
    "license_number": "TDB-34-12345",
    "city": "İstanbul",
    "district": "Kadıköy",
    "latitude": 40.99,
    "longitude": 29.03,
    "primary_specialty": "orthodontics",
    "sub_specialties": ["cosmetic"],
    "years_experience": 9,
    "languages": ["tr", "en"],
    "procedures": [{"code": "clear_aligners", "min_price": 90000, "max_price": 150000}],
    "brands": ["Invisalign"],
    "equipment": ["intraoral_scanner"],
    "price_tier": "standard",
    "accepts_international": True,
    "avg_response_hours": 6,
    "bio": "Şeffaf plak tedavisi ve yetişkin ortodontisi.",
}


async def _register_dentist(client) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "hekim@example.com",
            "password": "correct-horse",
            "full_name": "Test Hekim",
            "role": "dentist",
        },
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def test_patient_profile_round_trip(client, patient_headers):
    update = {
        "age": 40,
        "city": "İzmir",
        "anxiety_level": 5,
        "budget_tier": "premium",
        "language": "en",
        "dental_history": "İmplant",
        "allergies": ["lateks"],
    }
    response = await client.put("/api/v1/patients/me", headers=patient_headers, json=update)
    assert response.status_code == 200
    assert (await client.get("/api/v1/patients/me", headers=patient_headers)).json() == update


async def test_patient_profile_rejects_out_of_range_values(client, patient_headers):
    response = await client.put(
        "/api/v1/patients/me", headers=patient_headers, json={"anxiety_level": 9}
    )
    assert response.status_code == 422


async def test_dentist_creates_then_updates_clinic(client):
    headers = await _register_dentist(client)
    assert (await client.get("/api/v1/clinics/me", headers=headers)).status_code == 404

    created = await client.put("/api/v1/clinics/me", headers=headers, json=CLINIC)
    assert created.status_code == 200
    clinic_id = created.json()["id"]

    updated = await client.put(
        "/api/v1/clinics/me", headers=headers, json={**CLINIC, "years_experience": 10}
    )
    assert updated.json()["id"] == clinic_id
    assert updated.json()["years_experience"] == 10

    fetched = await client.get(f"/api/v1/clinics/{clinic_id}", headers=headers)
    assert fetched.json()["procedures"] == CLINIC["procedures"]
    assert "embedding" not in fetched.json()


async def test_clinic_validation(client):
    headers = await _register_dentist(client)
    bad_license = await client.put(
        "/api/v1/clinics/me", headers=headers, json={**CLINIC, "license_number": "12345"}
    )
    assert bad_license.status_code == 422

    unknown_procedure = {"code": "teleportation", "min_price": 1, "max_price": 2}
    response = await client.put(
        "/api/v1/clinics/me", headers=headers, json={**CLINIC, "procedures": [unknown_procedure]}
    )
    assert response.status_code == 422

    inverted = {"code": "clear_aligners", "min_price": 10, "max_price": 5}
    response = await client.put(
        "/api/v1/clinics/me", headers=headers, json={**CLINIC, "procedures": [inverted]}
    )
    assert response.status_code == 422


async def test_seed_creates_25_clinics_with_filters(client, patient_headers):
    everything = await client.get("/api/v1/clinics?limit=100", headers=patient_headers)
    assert len(everything.json()) == 25

    istanbul = await client.get("/api/v1/clinics?city=İstanbul", headers=patient_headers)
    assert {c["city"] for c in istanbul.json()} == {"İstanbul"}

    ortho = await client.get("/api/v1/clinics?specialty=orthodontics", headers=patient_headers)
    assert ortho.json() and all(c["primary_specialty"] == "orthodontics" for c in ortho.json())


async def test_catalog_lists_tariff_procedures(client):
    body = (await client.get("/api/v1/catalog")).json()
    assert body["currency"] == "TRY"
    assert "implant_single" in {p["code"] for p in body["procedures"]}
    assert "İstanbul" in body["cities"]
    istanbul = next(c for c in body["city_locations"] if c["name"] == "İstanbul")
    assert round(istanbul["latitude"]) == 41
    assert all(option["label"] for option in body["equipment_options"])
