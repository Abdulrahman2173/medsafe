from conftest import register, login, H, PW


def test_register_requires_consent(client):
    r = client.post("/api/v1/auth/register", json={"full_name": "A B", "email": "a@b.co", "password": PW,
                    "date_of_birth": "1990-01-01", "health_data_consent": False})
    assert r.status_code == 422


def test_weak_password_and_bad_email_rejected(client):
    base = {"full_name": "A B", "date_of_birth": "1990-01-01", "health_data_consent": True}
    assert client.post("/api/v1/auth/register", json={**base, "email": "a@b.co", "password": "short1"}).status_code == 422
    assert client.post("/api/v1/auth/register", json={**base, "email": "nope", "password": PW}).status_code == 422
    assert client.post("/api/v1/auth/register", json={**base, "email": "a@b.co", "password": PW, "date_of_birth": "2999-01-01"}).status_code == 422


def test_password_never_stored_plaintext(client, db):
    register(client)
    from app.models import User
    u = db.query(User).one()
    assert PW not in u.password_hash and u.password_hash.startswith("$argon2id$")


def test_duplicate_email(client):
    register(client)
    r = client.post("/api/v1/auth/register", json={"full_name": "X Y", "email": "PAT@example.com", "password": PW,
                    "date_of_birth": "1990-01-01", "health_data_consent": True})
    assert r.status_code == 409


def test_login_refresh_rotation_and_reuse_detection(client):
    register(client)
    t = login(client)
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": t["refresh_token"]})
    assert r.status_code == 200
    t2 = r.json()
    assert t2["refresh_token"] != t["refresh_token"]
    # reuse of the rotated token revokes everything
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": t["refresh_token"]}).status_code == 401
    assert client.get("/api/v1/patients/me", headers=H(t2)).status_code == 401


def test_logout_revokes_session(client):
    register(client)
    t = login(client)
    assert client.get("/api/v1/patients/me", headers=H(t)).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=H(t)).status_code == 200
    assert client.get("/api/v1/patients/me", headers=H(t)).status_code == 401


def test_lockout_after_failed_logins(client):
    register(client)
    for _ in range(5):
        assert client.post("/api/v1/auth/login", json={"email": "pat@example.com", "password": "wrong-password1"}).status_code == 401
    r = client.post("/api/v1/auth/login", json={"email": "pat@example.com", "password": PW})
    assert r.status_code == 429


def test_tampered_and_missing_tokens(client, patient):
    tok = patient["Authorization"].split()[1]
    bad = tok[:-3] + ("AAA" if not tok.endswith("AAA") else "BBB")
    assert client.get("/api/v1/patients/me", headers={"Authorization": f"Bearer {bad}"}).status_code == 401
    assert client.get("/api/v1/patients/me").status_code == 401


def test_password_reset_flow_revokes_sessions(client):
    register(client)
    t = login(client)
    r = client.post("/api/v1/auth/forgot-password", json={"email": "pat@example.com"}).json()
    new = "An0therStrongPass!"
    assert client.post("/api/v1/auth/reset-password", json={"token": r["dev_reset_token"], "new_password": new}).status_code == 200
    assert client.get("/api/v1/patients/me", headers=H(t)).status_code == 401
    assert client.post("/api/v1/auth/reset-password", json={"token": r["dev_reset_token"], "new_password": new}).status_code == 400
    login(client, pw=new)


def test_forgot_password_does_not_reveal_accounts(client):
    r = client.post("/api/v1/auth/forgot-password", json={"email": "ghost@example.com"})
    assert r.status_code == 200 and "dev_reset_token" not in r.json()


def test_email_verification(client):
    r = register(client)
    assert client.post("/api/v1/auth/verify-email", json={"token": r["dev_email_verification_token"]}).status_code == 200
    assert client.get("/api/v1/patients/me", headers=H(login(client))).json()["email_verified"] is True


def test_consistent_error_shape_no_internals(client):
    r = client.get("/api/v1/patients/me")
    assert r.json()["success"] is False and "code" in r.json()["error"]
    r = client.post("/api/v1/auth/login", json={"email": "x"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_security_headers(client):
    h = client.get("/api/v1/health").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"


def test_rate_limit_on_auth(client, monkeypatch):
    from app.core.config import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "rate_limit_enabled", True)
    monkeypatch.setattr(s, "auth_rate_limit_per_minute", 3)
    codes = [client.post("/api/v1/auth/login", json={"email": "z@z.co", "password": "x"}).status_code for _ in range(6)]
    assert 429 in codes
