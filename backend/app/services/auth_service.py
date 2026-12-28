"""Registration and login rules. Knows nothing about HTTP."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models import User

# Checked when the email is unknown, so that both kinds of failed login
# take about the same time and do not reveal which emails are registered.
DUMMY_HASH = hash_password("no-user-has-this-password")


class EmailAlreadyRegisteredError(Exception):
    pass


def register_user(db: Session, username: str, email: str, password: str) -> User:
    user = User(
        username=username,
        email=email.lower(),
        password_hash=hash_password(password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        # Let the database decide: checking first would leave a gap in which
        # two sign-ups with the same email could both pass the check.
        if error.orig.diag.constraint_name == "uq_users_email_lower":
            raise EmailAlreadyRegisteredError from error
        raise
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Return the user if the email and password match, otherwise None."""
    user = None
    if "\x00" not in email:  # PostgreSQL text cannot contain this character
        user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))

    password_ok = verify_password(password, user.password_hash if user else DUMMY_HASH)
    return user if user and password_ok else None
