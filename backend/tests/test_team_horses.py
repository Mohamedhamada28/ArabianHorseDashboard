from datetime import date, timedelta
from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db import get_engine, get_session
from app.main import app
from app.models import Role, User


def test_team_submission_postgres():
    with get_engine().connect() as connection:
        transaction = connection.begin()

        def sessions():
            with Session(connection, join_transaction_mode="create_savepoint") as session:
                yield session

        previous = dict(app.dependency_overrides)
        app.dependency_overrides[get_session] = sessions
        try:
            client = TestClient(app)
            path = "/api/v1/team-horses"
            fields = {"name": "QA horse", "gender": "Mare", "dob": "2025-01-01",
                      "sire_id": "AHF-00031", "dam_name": "Unreviewed dam"}
            assert client.post(path, data=fields).status_code == 401
            assert client.get(path).status_code == 401
            assert client.get(path + "/TEAM-example").status_code == 401
            for code, expected in [("viewer", 403), ("data_manager", 403), ("admin", 403), ("super_admin", 201)]:
                with Session(connection, join_transaction_mode="create_savepoint") as db:
                    role = db.scalar(select(Role).where(Role.code == code))
                    permissions = list(role.permissions)
                    assert permissions or code == "super_admin"
                    user = User(id=uuid4(), email=f"{uuid4()}@example.org", display_name="QA",
                                password_hash="unused", roles=[role])
                    db.add(user)
                    db.flush()
                    db.expunge_all()
                    db.commit()
                app.dependency_overrides[get_current_user] = lambda: user
                if expected == 403:
                    assert client.get(path).status_code == 403
                    assert client.get(path + "/TEAM-example").status_code == 403
                photo = BytesIO()
                Image.new("RGB", (4, 4)).save(photo, "PNG")
                response = client.post(path, data=fields, files={"photo": ("horse.png", photo.getvalue(), "image/png")})
                assert response.status_code == expected, response.text
            saved = response.json()
            assert saved["id"].startswith("TEAM-") and saved["photo"]
            assert saved["parents"]["Dam"] == {"name":"Unreviewed dam","id":None,"status":"Unverified"}
            assert saved["parents"]["Sire"]["id"] == fields["sire_id"]
            assert client.get(path + "/" + saved["id"]).json() == saved
            assert client.get(path, params={"q":saved["id"]}).json()["items"][0]["id"] == saved["id"]
            assert client.get("/api/v1/research/horses/" + saved["id"]).status_code == 404
            for override in [{"name":" "},{"gender":"Unknown"},{"dob":str(date.today()+timedelta(days=1))},
                             {"sire_name":"ambiguous"},{"sire_id":"AHF-00017"},{"dam_id":"invalid","dam_name":""}]:
                assert client.post(path,data=fields | override).status_code == 422
            assert client.post(path,data=fields,files={"photo":("bad.jpg",b"broken","image/jpeg")}).status_code == 422
            foal = client.post(path,data=fields | {"dam_name":"","dam_id":saved["id"],"dob":str(date.today())})
            assert foal.status_code == 201 and foal.json()["parents"]["Dam"]["id"] == saved["id"]
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous)
            transaction.rollback()
