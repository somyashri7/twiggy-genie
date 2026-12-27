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
