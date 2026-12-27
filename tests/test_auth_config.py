import os
import subprocess
import sys


def test_application_startup_fails_clearly_without_jwt_secret():
    environment = os.environ.copy()
    environment["JWT_SECRET_KEY"] = ""

    result = subprocess.run(
        [sys.executable, "-c", "import app.auth"],
        cwd=os.path.dirname(os.path.dirname(__file__)),
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "JWT_SECRET_KEY is required" in result.stderr
    assert "Traceback" in result.stderr


def test_eval_endpoint_disabled_in_production(monkeypatch):
    from fastapi.testclient import TestClient
    from main import app

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("ENABLE_EVAL_ENDPOINT", raising=False)
    client = TestClient(app)

    response = client.post(
        "/api/eval/token",
        json={"diet": "veg", "city": "Bengaluru", "allergens": [], "budget": 500},
    )
    assert response.status_code == 403
