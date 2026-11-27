"""Run locally in a private Windows session. Only the clipboard receives the code."""
from getpass import getpass
import subprocess

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.invitations import issue
from app.auth.passwords import verify_password
from app.db import get_engine
from app.models import User
from app.schemas.auth import InvitationEmail


def main():
    admin = input("Your Super Admin email: ").strip().lower()
    with Session(get_engine()) as session:
        actor = session.scalar(select(User).where(User.email == admin))
        password = getpass("Your password (hidden): ")
        if not actor or not actor.is_active or not verify_password(password, actor.password_hash):
            raise SystemExit("Authorization failed.")
        try:
            email = InvitationEmail(email=input("Teammate email: ")).email
            code = issue(session, actor, email)
            session.flush()
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                            "Set-Clipboard -Value ([Console]::In.ReadToEnd()) -ErrorAction Stop"],
                           input=code, text=True, check=True, capture_output=True)
            session.commit()
        except ValidationError:
            raise SystemExit("Invalid email.") from None
        except ValueError as e:
            raise SystemExit(str(e)) from None
        except Exception:
            raise SystemExit("Invitation issuance failed. Run again before sharing.") from None
        print("Invitation copied to clipboard. Share privately with the intended recipient. Valid for 7 days.")


if __name__ == "__main__":
    main()
