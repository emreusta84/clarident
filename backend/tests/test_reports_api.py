import io

from PIL import Image

from app.schemas.assessment import DISCLAIMER

from .images import intraoral_photo, landscape_photo


async def test_upload_creates_report_with_deterministic_estimate(upload):
    response = await upload("crowding_discoloration", complaint="Dişlerim çapraşık")
    assert response.status_code == 201
    body = response.json()

    assert body["provider"] == "mock"
    assert body["complaint"] == "Dişlerim çapraşık"
    assert body["disclaimer"] == DISCLAIMER
    assert body["complexity_level"] == "moderate"
    assert all(0 <= o["confidence"] <= 1 and o["regions"] for o in body["observations"])
    assert body["estimate"]["total_min"] == 93_000
    assert body["estimate"]["total_max"] == 206_500
    assert body["limitations"]


async def test_unrelated_image_returns_structured_422(upload, client, patient_headers):
    before = len((await client.get("/api/v1/reports", headers=patient_headers)).json())

    response = await upload(image=landscape_photo())

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "not_dental_image"
    assert "ağız içi" in detail["message"]
    after = len((await client.get("/api/v1/reports", headers=patient_headers)).json())
    assert after == before


async def test_corrupt_upload_returns_422(upload):
    response = await upload(image=b"definitely not an image")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_image"


async def test_unsupported_format_returns_422(upload):
    buffer = io.BytesIO()
    Image.new("RGB", (32, 32), (170, 60, 70)).save(buffer, "GIF")
    response = await upload(image=buffer.getvalue())
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_image"


async def test_oversized_upload_returns_413(upload, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "max_upload_bytes", 1024)
    response = await upload(image=intraoral_photo())
    assert response.status_code == 413


async def test_reports_are_private_to_their_owner(upload, client, login):
    report_id = (await upload("chipped_anterior")).json()["id"]

    other_patient = await login("hasta2@clarident.app")
    response = await client.get(f"/api/v1/reports/{report_id}", headers=other_patient)
    assert response.status_code == 404

    dentist = await login("klinik01@clarident.app")
    response = await client.get(f"/api/v1/reports/{report_id}", headers=dentist)
    assert response.status_code == 403


async def test_report_listing_is_newest_first(upload, client, patient_headers):
    created = (await upload("recession_missing")).json()
    listing = (await client.get("/api/v1/reports", headers=patient_headers)).json()
    assert listing[0]["id"] == created["id"]
    assert len(listing) == 2
