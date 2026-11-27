"""Serve the release build for browser tests. Login uses an uncommitted local viewer."""

import os
import socket
from pathlib import Path
from threading import Lock

import uvicorn
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.db import get_engine, get_session
from app.main import app
from app.models import Role, User


def main():
    dist = Path(__file__).resolve().parents[2] / "dist"
    lock = Lock()
    with get_engine().connect() as connection, socket.socket() as listener:
        transaction = connection.begin()

        def session_scope():
            with (
                lock,
                Session(
                    bind=connection, join_transaction_mode="create_savepoint"
                ) as session,
            ):
                yield session

        try:
            with Session(
                bind=connection, join_transaction_mode="create_savepoint"
            ) as session:
                viewer = session.scalars(
                    select(Role).where(Role.code == "viewer")
                ).one()
                session.add(
                    User(
                        email=os.environ["QA_EMAIL"],
                        display_name="Release reviewer",
                        password_hash=hash_password(os.environ.pop("QA_PASSWORD")),
                        roles=[viewer],
                    )
                )
                session.commit()
            app.dependency_overrides[get_session] = session_scope
            app.mount("/", StaticFiles(directory=dist, html=True))
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            print(f"QA_PORT={listener.getsockname()[1]}", flush=True)
            uvicorn.Server(uvicorn.Config(app, log_level="warning")).run(
                sockets=[listener]
            )
        finally:
            app.dependency_overrides.pop(get_session, None)
            transaction.rollback()


if __name__ == "__main__":
    main()
