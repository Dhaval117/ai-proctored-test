"""
Story 1.3 — Updated Contract Tests

Session endpoints (create / verify / get) now hit the real DB (SQLite in-memory).
Remaining endpoints (exam flow, proctoring, admin) still test against mock data.

The real DB is injected via FastAPI's dependency_overrides mechanism,
ensuring complete isolation between tests.
"""
from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

# ── Set SQLite test DB before any app import ─────────────────────────────────
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["PROCTORING_ENABLED"] = "true"

from app.main import app  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.mock_data import QUESTION_ID  # noqa: E402
from app.config import MAX_MAIN_QUESTIONS  # noqa: E402
from app.auth import get_password_hash  # noqa: E402
from app.models import AdminUser  # noqa: E402

# ─────────────────────────────────────────────
# Test DB Setup & Dependency Override
# ─────────────────────────────────────────────

TEST_ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)


@pytest.fixture(scope="session", autouse=True)
def create_test_tables():
    """Create all tables once for the full test session."""
    Base.metadata.create_all(TEST_ENGINE)
    yield
    Base.metadata.drop_all(TEST_ENGINE)


@pytest.fixture()
def db_session():
    """Provide a clean DB session per test, rolled back after each test."""
    connection = TEST_ENGINE.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture()
def client(db_session):
    """
    Provide a TestClient with the real DB session injected.
    app.state.mock_violations is reset before each test.
    """
    def override_get_db():
        try:
            yield db_session
        finally:
            pass  # rollback handled by db_session fixture

    app.dependency_overrides[get_db] = override_get_db

    # Reset mock violation state
    if hasattr(app.state, "mock_violations"):
        app.state.mock_violations = {}

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


# ─────────────────────────────────────────────

@pytest.fixture()
def admin_token(client, db_session):
    db_session.query(AdminUser).filter_by(email="testadmin@proctorai.local").delete()
    admin = AdminUser(email="testadmin@proctorai.local", hashed_password=get_password_hash("password"))
    db_session.add(admin)
    db_session.commit()
    r = client.post("/api/admin/login", data={"username": "testadmin@proctorai.local", "password": "password"})
    return r.json()["access_token"]

@pytest.fixture()
def auth_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


# Helper payloads
# ─────────────────────────────────────────────

VALID_CREATE_PAYLOAD = {
    "name": "Test Candidate",
    "email": "test@example.com",
    "language": "Python",
    "exam_tier": "INTERMEDIATE",
}

VALID_VERIFY_PAYLOAD = {
    "reference_photo": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ==",
}

VALID_ANSWER_PAYLOAD = {
    "question_id": QUESTION_ID,
    "transcribed_text": "A list is mutable while a tuple is immutable.",
}

VALID_EVENT_PAYLOAD = {
    "event_type": "TAB_SWITCH",
    "severity": "MEDIUM",
    "snapshot": None,
}


# ─────────────────────────────────────────────
# Health
# ─────────────────────────────────────────────

class TestHealth:
    def test_health_returns_ok(self, client, auth_headers):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


# ─────────────────────────────────────────────
# POST /api/sessions/create  (real DB)
# ─────────────────────────────────────────────

class TestCreateSession:
    def test_success_returns_201_with_uuids(self, client, auth_headers):
        r = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        assert r.status_code == 200
        body = r.json()
        # Must be a real UUID, not hardcoded mock
        assert len(body["session_id"]) == 36
        assert len(body["candidate_id"]) == 36
        assert body["status"] == "SETUP"
        assert "Session created" in body["message"]

    def test_same_email_reuses_candidate(self, client, auth_headers):
        r1 = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        r2 = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        assert r1.status_code == 200
        assert r2.status_code == 200
        # Same candidate, different session
        assert r1.json()["candidate_id"] == r2.json()["candidate_id"]
        assert r1.json()["session_id"] != r2.json()["session_id"]

    def test_missing_required_field_returns_422(self, client, auth_headers):
        payload = {k: v for k, v in VALID_CREATE_PAYLOAD.items() if k != "email"}
        r = client.post("/api/admin/sessions", headers=auth_headers, json=payload)
        assert r.status_code == 422

    def test_invalid_email_returns_422(self, client, auth_headers):
        r = client.post("/api/admin/sessions", headers=auth_headers, json={**VALID_CREATE_PAYLOAD, "email": "not-an-email"})
        assert r.status_code == 422

    def test_invalid_exam_tier_returns_422(self, client, auth_headers):
        r = client.post("/api/admin/sessions", headers=auth_headers, json={**VALID_CREATE_PAYLOAD, "exam_tier": "EXPERT"})
        assert r.status_code == 422


# ─────────────────────────────────────────────
# POST /api/sessions/{id}/verify  (real DB)
# ─────────────────────────────────────────────

class TestVerifySession:
    def _create_session(self, client, auth_headers) -> str:
        r = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        return r.json()["session_id"]

    def test_success_transitions_to_active(self, client, auth_headers):
        session_id = self._create_session(client, auth_headers)
        r = client.post(f"/api/sessions/{session_id}/verify", json=VALID_VERIFY_PAYLOAD)
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ACTIVE"
        assert "verified" in body["message"].lower()

    def test_unknown_session_returns_404(self, client, auth_headers):
        fake_id = "00000000-0000-0000-0000-000000000000"
        r = client.post(f"/api/sessions/{fake_id}/verify", json=VALID_VERIFY_PAYLOAD)
        assert r.status_code == 404

    def test_double_verify_returns_409(self, client, auth_headers):
        """Verifying an already-ACTIVE session should return 409 CONFLICT."""
        session_id = self._create_session(client, auth_headers)
        client.post(f"/api/sessions/{session_id}/verify", json=VALID_VERIFY_PAYLOAD)
        r = client.post(f"/api/sessions/{session_id}/verify", json=VALID_VERIFY_PAYLOAD)
        assert r.status_code == 409

    def test_missing_photo_returns_422(self, client, auth_headers):
        session_id = self._create_session(client, auth_headers)
        r = client.post(f"/api/sessions/{session_id}/verify", json={})
        assert r.status_code == 422

    def test_expired_session_returns_403(self, client, auth_headers, db_session):
        from datetime import datetime, timezone, timedelta
        from app.models import ExamSession
        r_create = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        session_id = r_create.json()["session_id"]
        
        # Manually expire the session in DB
        db_session.query(ExamSession).filter_by(id=session_id).update(
            {"expires_at": datetime.now(timezone.utc) - timedelta(hours=1)}
        )
        db_session.commit()
        
        r = client.get(f"/api/sessions/{session_id}/verify")
        assert r.status_code == 403
        assert "expired" in r.json()["detail"]["message"].lower()


# ─────────────────────────────────────────────
# GET /api/sessions/{id}  (real DB)
# ─────────────────────────────────────────────

class TestGetSession:
    def test_success_returns_full_detail(self, client, auth_headers):
        r_create = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        session_id = r_create.json()["session_id"]

        r = client.get(f"/api/sessions/{session_id}")
        assert r.status_code == 200
        body = r.json()
        assert body["session_id"] == session_id
        assert body["status"] == "SETUP"
        assert body["violation_count"] == 0
        assert body["risk_score"] == 0
        assert body["language"] == "Python"
        assert body["candidate_name"] == "Test Candidate"

    def test_status_updates_after_verify(self, client, auth_headers):
        """Session fetched after verify should show ACTIVE status."""
        r_create = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        session_id = r_create.json()["session_id"]
        client.post(f"/api/sessions/{session_id}/verify", json=VALID_VERIFY_PAYLOAD)

        r = client.get(f"/api/sessions/{session_id}")
        assert r.status_code == 200
        assert r.json()["status"] == "ACTIVE"

    def test_unknown_session_returns_404(self, client, auth_headers):
        r = client.get("/api/sessions/00000000-0000-0000-0000-000000000000")
        assert r.status_code == 404


# ─────────────────────────────────────────────
# Exam endpoints (still mocked)
# ─────────────────────────────────────────────

class TestGetNextQuestion:
    def test_success(self, client, auth_headers):
        r_create = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        session_id = r_create.json()["session_id"]
        r_verify = client.post(f"/api/sessions/{session_id}/verify", json=VALID_VERIFY_PAYLOAD)
        exam_token = r_verify.json()["exam_token"]
        r = client.get(f"/api/sessions/{session_id}/next-question", headers={"X-Exam-Token": exam_token})
        assert r.status_code == 200
        body = r.json()
        assert "question_id" in body
        assert "question_text" in body
        assert body["total_main_questions"] == MAX_MAIN_QUESTIONS

    def test_unknown_session_returns_404(self, client, auth_headers):
        r = client.get("/api/sessions/00000000-0000-0000-0000-000000000000/next-question")
        assert r.status_code == 404


class TestSubmitAnswer:
    def test_success(self, client, auth_headers):
        r_create = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        session_id = r_create.json()["session_id"]
        r_verify = client.post(f"/api/sessions/{session_id}/verify", json=VALID_VERIFY_PAYLOAD)
        exam_token = r_verify.json()["exam_token"]
        client.get(f"/api/sessions/{session_id}/next-question", headers={"X-Exam-Token": exam_token})
        r = client.post(f"/api/sessions/{session_id}/submit-answer", json=VALID_ANSWER_PAYLOAD, headers={"X-Exam-Token": exam_token})
        assert r.status_code == 200
        body = r.json()
        assert 0 <= body["evaluation_score"] <= 10
        assert body["next_action"] in ("FOLLOW_UP", "NEXT_QUESTION", "EXAM_COMPLETE")

    def test_empty_answer_rejected(self, client, auth_headers):
        r_create = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        session_id = r_create.json()["session_id"]
        r_verify = client.post(f"/api/sessions/{session_id}/verify", json=VALID_VERIFY_PAYLOAD)
        exam_token = r_verify.json()["exam_token"]
        r = client.post(
            f"/api/sessions/{session_id}/submit-answer",
            json={**VALID_ANSWER_PAYLOAD, "transcribed_text": ""},
            headers={"X-Exam-Token": exam_token}
        )
        assert r.status_code == 422

    def test_submit_bad_answer_preserves_main_feedback(self, client, auth_headers):
        from unittest.mock import patch
        
        class CustomMockLLM:
            def __init__(self, **kwargs):
                self.invoke_count = 0
                self.struct_count = 0
            def invoke(self, prompt):
                from langchain_core.messages import AIMessage
                self.invoke_count += 1
                return AIMessage(content=f"Custom mock question {self.invoke_count}")
            def with_structured_output(self, schema):
                outer_self = self
                class MockStructured:
                    def invoke(self, prompt):
                        outer_self.struct_count += 1
                        if outer_self.struct_count == 1:
                            return schema(is_satisfactory=False, feedback="Main answer lacking", action="followup", score=5)
                        else:
                            return schema(is_satisfactory=True, feedback="Follow-up good", action="next_question", score=8)
                return MockStructured()

        with patch("app.orchestrator.nodes.get_llm", return_value=CustomMockLLM()):
            r_create = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
            session_id = r_create.json()["session_id"]
            r_verify = client.post(f"/api/sessions/{session_id}/verify", json=VALID_VERIFY_PAYLOAD)
            exam_token = r_verify.json()["exam_token"]
            
            client.get(f"/api/sessions/{session_id}/next-question", headers={"X-Exam-Token": exam_token})
            
            # Answer 1 triggers follow-up
            r1 = client.post(f"/api/sessions/{session_id}/submit-answer", json=VALID_ANSWER_PAYLOAD, headers={"X-Exam-Token": exam_token})
            assert r1.status_code == 200
            assert r1.json()["next_action"] == "FOLLOW_UP"
            
            client.get(f"/api/sessions/{session_id}/next-question", headers={"X-Exam-Token": exam_token})
            
            # Answer 2 finishes it
            r2 = client.post(f"/api/sessions/{session_id}/submit-answer", json=VALID_ANSWER_PAYLOAD, headers={"X-Exam-Token": exam_token})
            assert r2.status_code == 200
            assert r2.json()["next_action"] == "NEXT_QUESTION"
            
            # Verify via admin endpoint
            r_admin = client.get(f"/api/admin/sessions/{session_id}", headers=auth_headers)
            qas = r_admin.json()["qa_transcript"]
            
            assert len(qas) == 2
            assert qas[0]["is_follow_up"] is False
            assert qas[0]["evaluation_feedback"] == "Main answer lacking"
            assert qas[0]["evaluation_score"] == 8  # Score should update to latest score
            
            assert qas[1]["is_follow_up"] is True
            assert qas[1]["evaluation_feedback"] == "Follow-up good"
            assert qas[1]["evaluation_score"] is None


# ─────────────────────────────────────────────
# Proctoring endpoint (still mocked)
# ─────────────────────────────────────────────

class TestLogEvent:
    def _create_session(self, client, auth_headers) -> tuple[str, str]:
        r_create = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        session_id = r_create.json()["session_id"]
        r_verify = client.post(f"/api/sessions/{session_id}/verify", json=VALID_VERIFY_PAYLOAD)
        exam_token = r_verify.json()["exam_token"]
        return session_id, exam_token

    def test_first_violation_returns_active(self, client, auth_headers):
        session_id, exam_token = self._create_session(client, auth_headers)
        r = client.post(f"/api/sessions/{session_id}/log-event", json=VALID_EVENT_PAYLOAD, headers={"X-Exam-Token": exam_token})
        assert r.status_code == 200
        body = r.json()
        assert body["violation_count"] == 1
        assert body["session_status"] == "ACTIVE"

    def test_third_violation_suspends_session(self, client, auth_headers):
        session_id, exam_token = self._create_session(client, auth_headers)
        for _ in range(3):
            r = client.post(f"/api/sessions/{session_id}/log-event", json=VALID_EVENT_PAYLOAD, headers={"X-Exam-Token": exam_token})
        assert r.json()["session_status"] == "SUSPENDED"

    def test_low_severity_does_not_suspend(self, client, auth_headers):
        session_id, exam_token = self._create_session(client, auth_headers)
        low_payload = {**VALID_EVENT_PAYLOAD, "severity": "LOW"}
        for _ in range(5):
            r = client.post(f"/api/sessions/{session_id}/log-event", json=low_payload, headers={"X-Exam-Token": exam_token})
        assert r.json()["session_status"] == "ACTIVE"

    def test_invalid_event_type_rejected(self, client, auth_headers):
        session_id, exam_token = self._create_session(client, auth_headers)
        r = client.post(
            f"/api/sessions/{session_id}/log-event",
            json={**VALID_EVENT_PAYLOAD, "event_type": "INVALID_TYPE"},
            headers={"X-Exam-Token": exam_token}
        )
        assert r.status_code == 422


class TestProctoringConfig:
    def test_get_config_default(self, client, auth_headers):
        r = client.get("/api/proctoring/config")
        assert r.status_code == 200
        body = r.json()
        assert "proctoring_enabled" in body
        assert "allow_toggle" in body

    def test_log_event_when_disabled(self, client, auth_headers):
        from unittest.mock import patch
        r_create = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        session_id = r_create.json()["session_id"]
        r_verify = client.post(f"/api/sessions/{session_id}/verify", json=VALID_VERIFY_PAYLOAD)
        exam_token = r_verify.json()["exam_token"]
        
        with patch("app.routers.proctor_router.PROCTORING_ENABLED", False), \
             patch("app.crud.PROCTORING_ENABLED", False):
            r = client.post(f"/api/sessions/{session_id}/log-event", json=VALID_EVENT_PAYLOAD, headers={"X-Exam-Token": exam_token})
            assert r.status_code == 200
            body = r.json()
            assert body["violation_count"] == 0
            assert body["session_status"] == "ACTIVE"
            assert "disabled" in body["warning_message"].lower()


# ─────────────────────────────────────────────
# Admin endpoints (still mocked)
# ─────────────────────────────────────────────

class TestAdminSessionList:
    def test_returns_list(self, client, auth_headers):
        r = client.get("/api/admin/sessions", headers=auth_headers)
        assert r.status_code == 200
        body = r.json()
        assert "sessions" in body
        assert isinstance(body["sessions"], list)

    def test_filter_by_status(self, client, auth_headers):
        r = client.get("/api/admin/sessions?status=COMPLETED", headers=auth_headers)
        assert r.status_code == 200
        for s in r.json()["sessions"]:
            assert s["status"] == "COMPLETED"

    def test_filter_by_language(self, client, auth_headers):
        r = client.get("/api/admin/sessions?language=Python", headers=auth_headers)
        assert r.status_code == 200
        for s in r.json()["sessions"]:
            assert s["language"].lower() == "python"

    def test_invalid_status_rejected(self, client, auth_headers):
        r = client.get("/api/admin/sessions?status=INVALID_STATUS", headers=auth_headers)
        assert r.status_code == 422


class TestAdminSessionDetail:
    def test_success(self, client, auth_headers):
        r_create = client.post("/api/admin/sessions", headers=auth_headers, json=VALID_CREATE_PAYLOAD)
        session_id = r_create.json()["session_id"]
        r = client.get(f"/api/admin/sessions/{session_id}", headers=auth_headers)
        assert r.status_code == 200
        body = r.json()
        assert "session" in body
        assert "qa_transcript" in body
        assert "proctoring_logs" in body

    def test_unknown_session_returns_404(self, client, auth_headers):
        r = client.get("/api/admin/sessions/00000000-0000-0000-0000-000000000000", headers=auth_headers)
        assert r.status_code == 404

class TestJWTAuth:
    def test_default_jwt_expiry_is_24_hours(self):
        from app.auth import create_access_token
        import jwt
        from app.auth import SECRET_KEY, ALGORITHM
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).timestamp()
        token = create_access_token({"sub": "test@test.com"})
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        
        # Expiry should be around 24 hours (86400 seconds) from now
        assert payload["exp"] - now > 86300
        assert payload["exp"] - now <= 86400
