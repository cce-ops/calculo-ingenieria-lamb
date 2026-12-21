"""Pruebas de regresión del núcleo LTI: control de sesión/rol y firma de outcomes."""


def _client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def _session(is_instructor: bool) -> str:
    from app import db, sessions

    db.init_db()
    role = "profe" if is_instructor else "alumno"
    uid = db.upsert_user(
        f"u-{role}", f"ctx-{role}", role,
        f"Persona {role}", f"{role}@example.com",
    )
    return sessions.create_session(uid, "rl-core", "ctx-core", is_instructor)


def test_sin_sesion_401_y_estudiante_403():
    student_token = _session(False)
    with _client() as c:
        assert c.get("/setup").status_code == 401
        assert c.get("/dashboard").status_code == 401
        assert c.get(f"/setup?session={student_token}").status_code == 403
        assert c.get(f"/dashboard?session={student_token}").status_code == 403
        r = c.post(f"/grades/set?session={student_token}", json={"user_id": 1, "score": 1.0})
        assert r.status_code == 403


def test_send_grade_firma_oauth_y_xml(monkeypatch):
    from app import settings_store
    from app.lti import outcomes

    with _client() as c:
        assert c.get("/healthz").status_code == 200
        settings_store.set_value("lti_consumer_key", "clave-test")
        settings_store.set_value("lti_secret", "secreto-test")

        captured = {}

        class FakeResponse:
            status_code = 200
            text = "<imsx_POXEnvelopeResponse><imsx_codeMajor>success</imsx_codeMajor></imsx_POXEnvelopeResponse>"

        def fake_post(url, content, headers, timeout):
            captured.update(url=url, content=content, headers=headers, timeout=timeout)
            return FakeResponse()

        monkeypatch.setattr(outcomes.httpx, "post", fake_post)
        result = outcomes.send_grade("sourced-123", "http://lms.example/outcomes", 0.75, "bien hecho")

    assert result == {"success": True, "status_code": 200, "detail": "ok"}
    assert captured["url"] == "http://lms.example/outcomes"
    auth = captured["headers"]["Authorization"]
    for key in ("oauth_consumer_key=", "oauth_signature=", "oauth_body_hash=", "oauth_signature_method="):
        assert key in auth
    assert b"<sourcedId>sourced-123</sourcedId>" in captured["content"]
    assert b"<textString>0.75</textString>" in captured["content"]
