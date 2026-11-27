"""Create the initial super administrator after applying database migrations."""

from getpass import getpass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.auth.seed import seed_roles
from app.db import get_engine
from app.models import Role, User


def main() -> None:
    email = input("Super administrator email: ").strip().lower()
    display_name = input("Display name: ").strip()
    password = getpass("Password (minimum 12 characters): ")
    confirmation = getpass("Repeat password: ")
    if password != confirmation or len(password) < 12:
        raise SystemExit("Passwords must match and be at least 12 characters.")
    with Session(get_engine()) as session:
        if session.scalar(select(User.id).join(User.roles).where(Role.code == "super_admin").limit(1)):
            raise SystemExit("A super administrator already exists; refusing to create another bootstrap account.")
        seed_roles(session)
        role = session.scalar(select(Role).where(Role.code == "super_admin"))
        session.add(User(email=email, display_name=display_name, password_hash=hash_password(password), roles=[role]))
        session.commit()
    print("Super administrator created. The submitted password was not stored in plaintext.")


if __name__ == "__main__":
    main()
