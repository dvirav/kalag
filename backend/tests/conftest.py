import os
import tempfile
from pathlib import Path

# חייב לקרות לפני ש-app.db נטען: DB זמני לבדיקות
_tmp = Path(tempfile.mkdtemp(prefix="misdar-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp / 'test.db'}"
os.environ["APP_ENV"] = "dev"
os.environ["EDIT_CODE"] = "4321"
os.environ["FRONTEND_DIST"] = str(_tmp / "no-dist")

import pytest  # noqa: E402


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from app import auth
    from app.bootstrap import seed_fake_people, seed_structure
    from app.db import Base, SessionLocal, engine
    from app.main import app

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    auth._FAILS.clear()
    auth._ALL_FAILS.clear()
    with SessionLocal() as db:
        seed_structure(db)
        seed_fake_people(db)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def editor(client):
    r = client.post("/api/auth", json={"code": "4321"})
    assert r.status_code == 200
    return client
