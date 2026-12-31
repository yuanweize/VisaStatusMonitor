"""Offline HTTP regression through real main app and disposable SQLite."""
import os
from pathlib import Path
import tempfile
import subprocess
import sys

if __name__ != "__main__":
    def test_http_lifecycle():
        subprocess.run([sys.executable, __file__], check=True)


if __name__ == "__main__":
    # Set before importing main and never use production database.
    temp = tempfile.TemporaryDirectory(prefix="visa-http-")
    root = Path(temp.name)
    os.environ["DATABASE_URL"] = f"sqlite:///{root / 'db.sqlite'}"
    os.environ["SECRET_KEY"] = "test-only-signing-key-not-used-in-production"
    os.environ["LOG_DIR"] = str(root / "logs")
    os.environ["ADMIN_USER_IDS"] = ""
    from fastapi.testclient import TestClient
    from main import app
    from app.core.config import settings
    from app.core.security import generate_password_reset_token


    def run_http_lifecycle(monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        with TestClient(app) as c:
            assert c.get("/health").json()["scheduler_running"]
            for username in ("alice", "bob"):
                r = c.post("/api/auth/register", json={"username": username, "email": username+"@example.com", "password": "testpassword"})
                assert r.status_code == 200, r.text
            def login(name):
                r = c.post("/api/auth/login", json={"username": name, "password": "testpassword"})
                assert r.status_code == 200, r.text
                return r.json()
            alice, bob = login("alice"), login("bob")
            def bearer(token):
                return {"Authorization": "Bearer " + token}
            a = bearer(alice["access_token"])
            b = bearer(bob["access_token"])
            bid = bob["user"]["id"]
            assert c.get("/api/auth/me", headers=a).json()["username"] == "alice"
            assert c.put("/api/users/profile", headers=a,
                         json={"timezone": None, "preferred_language": None}).status_code == 200
            assert login("alice")["user"]["timezone"] == "UTC"
            assert login("alice")["user"]["preferred_language"] == "en"
            # Simulate a pre-existing database row written by an older release.
            from app.core.database import SessionLocal
            from app.models.user import User
            with SessionLocal() as db:
                row = db.get(User, alice["user"]["id"])
                row.timezone = None
                row.preferred_language = None
                db.commit()
            legacy = login("alice")
            assert legacy["user"]["timezone"] == "UTC"
            assert legacy["user"]["preferred_language"] == "en"
            refreshed = c.post("/api/auth/refresh", json={"refresh_token": legacy["refresh_token"]})
            assert refreshed.status_code == 200, refreshed.text
            assert refreshed.json()["user"]["timezone"] == "UTC"
            assert c.get("/api/auth/me", headers=a).json()["preferred_language"] == "en"
            assert c.get("/api/auth/me", headers=bearer(alice["refresh_token"])).status_code == 401
            assert c.get("/api/auth/me", headers=bearer(generate_password_reset_token("alice@example.com"))).status_code == 401
            assert c.post("/api/auth/refresh", json={"refresh_token": alice["access_token"]}).status_code == 401
            assert c.post("/api/auth/refresh", json={"refresh_token": alice["refresh_token"]}).status_code == 200
            assert c.get("/api/users/", headers=a).status_code == 403
            assert c.get("/api/health/detailed", headers=a).status_code == 403
            assert c.get("/api/system/statistics", headers=a).status_code == 403
            assert c.post("/api/system/plugins/CZ/test", headers=a).status_code == 403
            assert c.get(f"/api/users/{bid}", headers=a).status_code == 403
            assert c.delete(f"/api/users/{bid}", headers=a).status_code == 403
            assert c.post(f"/api/users/{bid}/activate", headers=a).status_code == 403
            monkeypatch.setattr(settings, "ADMIN_USER_IDS", str(alice["user"]["id"]))
            assert c.get("/api/users/", headers=a).status_code == 200
            assert c.delete(f"/api/users/{bid}", headers=a).status_code == 200
            assert c.get("/api/auth/me", headers=b).status_code == 403
            assert c.post("/api/auth/refresh", json={"refresh_token": bob["refresh_token"]}).status_code == 401
            assert c.post("/api/auth/change-password", headers=a, json={"old_password":"invalid","new_password":"newpassword"}).status_code == 400
            assert c.post("/api/auth/change-password", headers=a, json={"old_password":"testpassword","new_password":"newpassword"}).status_code == 200
            assert c.get("/api/auth/me", headers=a).status_code == 401
            assert c.post("/api/auth/refresh", json={"refresh_token": alice["refresh_token"]}).status_code == 401
            assert c.post("/api/auth/login", json={"username":"alice","password":"newpassword"}).status_code == 200
            response = c.post("/api/auth/register", json={"username":"third","email":"bad-email","password":"sensitive-value"})
            assert response.status_code == 422
            assert "sensitive-value" not in response.text

    from pytest import MonkeyPatch
    with MonkeyPatch.context() as monkeypatch:
        run_http_lifecycle(monkeypatch, root)
