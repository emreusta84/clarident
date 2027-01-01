async def _report_and_top_match(upload, client, headers, case="crowding_discoloration"):
    report = (await upload(case)).json()
    matches = await client.get(f"/api/v1/reports/{report['id']}/matches", headers=headers)
    return report, matches.json()[0]


async def _owner_headers(client, login, clinic_id, patient_headers):
    clinics = (await client.get("/api/v1/clinics?limit=100", headers=patient_headers)).json()
    license_number = next(c["license_number"] for c in clinics if c["id"] == clinic_id)
    # Seeded licences end in 10000 + index * 137, which maps back to the owner's email.
    index = (int(license_number.split("-")[2]) - 10000) // 137
    return await login(f"klinik{index:02d}@clarident.app")


async def test_patient_sends_request_with_report_summary(upload, client, patient_headers):
    report, match = await _report_and_top_match(upload, client, patient_headers)

    response = await client.post(
        "/api/v1/consultations",
        headers=patient_headers,
        json={"report_id": report["id"], "clinic_id": match["clinic"]["id"], "message": "Merhaba"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "new"
    assert body["match_percent"] == match["match_percent"]
    assert body["clinic"]["clinic_name"] == match["clinic"]["clinic_name"]
    assert body["report"]["findings"] == [o["label"] for o in report["observations"]]
    assert body["report"]["estimate"]["total_min"] == report["estimate"]["total_min"]
    assert body["patient"]["full_name"] == "Deniz Yılmaz"
    assert body["budget_alignment"] in {"aligned", "near", "mismatch"}


async def test_duplicate_request_is_rejected(upload, client, patient_headers):
    report, match = await _report_and_top_match(upload, client, patient_headers)
    payload = {"report_id": report["id"], "clinic_id": match["clinic"]["id"]}

    first = await client.post("/api/v1/consultations", headers=patient_headers, json=payload)
    second = await client.post("/api/v1/consultations", headers=patient_headers, json=payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "already_requested"


async def test_request_requires_own_report_and_existing_clinic(
    upload, client, patient_headers, login
):
    report, match = await _report_and_top_match(upload, client, patient_headers)

    other = await login("hasta2@clarident.app")
    stolen = await client.post(
        "/api/v1/consultations",
        headers=other,
        json={"report_id": report["id"], "clinic_id": match["clinic"]["id"]},
    )
    assert stolen.status_code == 404

    missing_clinic = await client.post(
        "/api/v1/consultations",
        headers=patient_headers,
        json={"report_id": report["id"], "clinic_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert missing_clinic.status_code == 404
    assert missing_clinic.json()["detail"]["code"] == "clinic_not_found"


async def test_dentist_sees_and_progresses_incoming_lead(upload, client, patient_headers, login):
    report, match = await _report_and_top_match(upload, client, patient_headers, "chipped_anterior")
    created = await client.post(
        "/api/v1/consultations",
        headers=patient_headers,
        json={"report_id": report["id"], "clinic_id": match["clinic"]["id"]},
    )
    consultation_id = created.json()["id"]
    dentist = await _owner_headers(client, login, match["clinic"]["id"], patient_headers)

    inbox = (await client.get("/api/v1/consultations", headers=dentist)).json()
    assert consultation_id in {c["id"] for c in inbox}

    updated = await client.patch(
        f"/api/v1/consultations/{consultation_id}", headers=dentist, json={"status": "scheduled"}
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "scheduled"

    scheduled = await client.get("/api/v1/consultations?status=scheduled", headers=dentist)
    assert [c["id"] for c in scheduled.json()] == [consultation_id]

    mine = (await client.get("/api/v1/consultations", headers=patient_headers)).json()
    assert next(c for c in mine if c["id"] == consultation_id)["status"] == "scheduled"


async def test_only_the_owning_clinic_can_change_status(upload, client, patient_headers, login):
    report, match = await _report_and_top_match(upload, client, patient_headers)
    created = await client.post(
        "/api/v1/consultations",
        headers=patient_headers,
        json={"report_id": report["id"], "clinic_id": match["clinic"]["id"]},
    )
    consultation_id = created.json()["id"]
    url = f"/api/v1/consultations/{consultation_id}"

    as_patient = await client.patch(url, headers=patient_headers, json={"status": "archived"})
    assert as_patient.status_code == 403

    owner = await _owner_headers(client, login, match["clinic"]["id"], patient_headers)
    everyone = [f"klinik{i:02d}@clarident.app" for i in (1, 2)]
    for email in everyone:
        headers = await login(email)
        if headers == owner:
            continue
        response = await client.patch(url, headers=headers, json={"status": "archived"})
        assert response.status_code == 404

    invalid = await client.patch(url, headers=owner, json={"status": "done"})
    assert invalid.status_code == 422


async def test_seeded_dashboards_have_leads(client, login):
    seen = 0
    for index in range(1, 26):
        headers = await login(f"klinik{index:02d}@clarident.app")
        seen += len((await client.get("/api/v1/consultations", headers=headers)).json())
    assert seen == 6
