import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient

# Isolate every run from developer credentials and databases.
workspace = tempfile.TemporaryDirectory()
os.environ.update(DATABASE_URL=f"sqlite:///{Path(workspace.name) / 'test.db'}",
                  SECRET_KEY="test-only-signing-key-for-regression-tests",
                  GOOGLE_CLIENT_ID="unit-test-client", MONGODB_URI="mongodb://localhost:27017",
                  CLOUDINARY_CLOUD_NAME="local", CLOUDINARY_API_KEY="test",
                  CLOUDINARY_API_SECRET="test", GEMINI_API_KEY="test")

from app.config.database import SessionLocal
from app.main import app
from app.models.user import User
from app.utils.analysis_parser import parse_keyword_gap
from app.utils.cloudinary_upload import upload_pdf
from app.utils.rate_limit import check_and_increment_rate_limit


class ApiFlows(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.credentials = {"email": f"{uuid4().hex}@example.com", "password": "sample-password"}
        result = self.client.post("/auth/register", json={**self.credentials, "full_name": "Test User"})
        self.assertEqual(result.status_code, 201, result.text)
        self.session = result.json()
        self.headers = {"Authorization": "Bearer " + self.session["access_token"]}
        self.user_id = UUID(self.session["user"]["id"])

    def test_login_refresh_rotation_and_logout(self):
        result = self.client.post("/auth/login", json=self.credentials)
        self.assertEqual(result.status_code, 200)
        old = result.json()["refresh_token"]
        refreshed = self.client.post("/auth/refresh", json={"refresh_token": old})
        self.assertEqual(refreshed.status_code, 200, refreshed.text)
        new = refreshed.json()
        self.assertNotEqual(old, new["refresh_token"])
        self.assertEqual(self.client.post("/auth/refresh", json={"refresh_token": old}).status_code, 401)
        headers = {"Authorization": "Bearer " + new["access_token"]}
        self.assertEqual(self.client.get("/auth/me", headers=headers).json()["id"], str(self.user_id))
        self.assertEqual(self.client.post("/auth/logout", headers=headers).status_code, 200)
        self.assertEqual(self.client.post("/auth/refresh", json={"refresh_token": new["refresh_token"]}).status_code, 401)

    @patch("app.routes.auth.id_token.verify_oauth2_token")
    def test_google_verification_and_repeat_login(self, verify):
        verify.side_effect = ValueError("invalid")
        self.assertEqual(self.client.post("/auth/oauth", json={"id_token": "fixture"}).status_code, 401)
        verify.side_effect = None
        verify.return_value = {"sub": uuid4().hex, "email": self.credentials["email"], "email_verified": True}
        self.assertEqual(self.client.post("/auth/oauth", json={"id_token": "fixture"}).status_code, 409)
        verify.return_value["email"] = f"{uuid4().hex}@gmail.com"
        first = self.client.post("/auth/oauth", json={"id_token": "fixture"})
        second = self.client.post("/auth/oauth", json={"id_token": "fixture"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["user"]["id"], second.json()["user"]["id"])
        self.assertEqual(verify.call_args.args[2], "unit-test-client")

    @patch("app.routes.analysis.resumes_collection")
    def test_invalid_resume_preserves_quota(self, resumes):
        for document, expected in [(None, 404), ({"is_parseable": False}, 400)]:
            resumes.find_one.return_value = document
            result = self.client.post("/analysis/analyze/example", headers=self.headers, json={})
            self.assertEqual(result.status_code, expected)
        self.assertEqual(self.client.get("/analysis/usage", headers=self.headers).json()["used"], 0)

    def test_concurrent_quota_and_reset(self):
        def reserve(_):
            with SessionLocal() as db:
                try:
                    return check_and_increment_rate_limit(db.get(User, self.user_id), db)
                except HTTPException as error:
                    return error.status_code
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(reserve, range(5)))
        self.assertEqual(sorted(results), [0, 1, 2, 429, 429])
        for action in ["upgrade", "downgrade"]:
            self.assertEqual(self.client.post("/plan/" + action, headers=self.headers).status_code, 200)
        self.assertEqual(reserve(0), 429)
        with SessionLocal() as db:
            db.get(User, self.user_id).ai_calls_reset_at = datetime.now(timezone.utc) - timedelta(days=31)
            db.commit()
        self.assertEqual(reserve(0), 2)

    @patch("app.routes.analysis.analyses_collection")
    @patch("app.routes.analysis.resumes_collection")
    @patch("app.routes.analysis.genai.Client")
    def test_analysis_stream_is_saved(self, google, resumes, analyses):
        async def chunks():
            yield SimpleNamespace(text="### SCORE: 84\n### SUMMARY\nClear experience.")
        client = google.return_value.aio.__aenter__.return_value
        client.models.generate_content_stream = AsyncMock(return_value=chunks())
        resumes.find_one.return_value = {"full_text": "Example resume", "is_parseable": True}
        result = self.client.post("/analysis/analyze/example", headers=self.headers, json={})
        self.assertEqual(result.status_code, 200)
        self.assertIn("data: [DONE]", result.text)
        doc = analyses.insert_one.call_args.args[0]
        self.assertEqual((doc["score"], doc["sections"]["SUMMARY"]), (84, "Clear experience."))
        self.assertEqual(doc["user_id"], str(self.user_id))


class ParsingAndStorage(unittest.TestCase):
    def test_keyword_headings_and_zero_percent(self):
        section = "**Matched keywords:**\n- SQL\n**Keywords not found in the resume:** Java, Python\nMatch percentage: 0%"
        data = parse_keyword_gap({"KEYWORD MATCH": section})
        self.assertEqual((data["matched"], data["missing"], data["match_percentage"]), (["SQL"], ["Java", "Python"], 0))

    @patch("app.utils.cloudinary_upload.cloudinary.uploader.upload")
    def test_repeated_uploads_have_distinct_authenticated_ids(self, upload):
        upload.side_effect = lambda file, **kwargs: {"public_id": kwargs["public_id"]}
        first, second = [upload_pdf(b"document", "user") for _ in range(2)]
        self.assertNotEqual(first["public_id"], second["public_id"])
        self.assertIn("/raw/authenticated/s--", first["url"])
        self.assertFalse(upload.call_args.kwargs["overwrite"])
