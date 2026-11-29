"""Private, interactive account provisioning: python -m backend.accounts owner|friend."""
import argparse
import getpass
import re
import sys
from threading import BoundedSemaphore

from argon2 import PasswordHasher
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import IntegrityError

from .db import migrate, open_database

hasher = PasswordHasher()
hash_slots = BoundedSemaphore(2)


class PrivateEmail(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: str = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        value = value.strip().casefold()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Invalid email")
        return value


class AccountInput(PrivateEmail):
    password: str = Field(min_length=1, max_length=256, repr=False)


def clean_name(value):
    value = value.strip()
    if not 1 <= len(value) <= 80 or not value.isprintable():
        raise ValueError("Invalid display name")
    return value


def provision(engine, role, name, email, password):
    account = AccountInput(email=email, password=password)
    if len(password) < 12:
        raise ValueError("Use at least 12 characters")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO users (role,name,email,password_hash) VALUES (?,?,?,?)",
            (role, clean_name(name), account.email, hasher.hash(password)),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("owner", "friend"))
    args = parser.parse_args()
    if not sys.stdin.isatty():
        parser.exit(1, "Use an interactive terminal for private provisioning.\n")
    engine = open_database()
    try:
        migrate(engine)
        email = input("Email: ")
        name = input("Display name: ")
        password = getpass.getpass()
        if password != getpass.getpass("Confirm password: "):
            parser.exit(1, "Passwords differ.\n")
        provision(engine, args.role, name, email, password)
    except IntegrityError:
        parser.exit(1, "Email or owner already provisioned.\n")
    except ValueError:
        parser.exit(1, "Check email, display name and password (12–256 characters).\n")
    finally:
        engine.dispose()
    print("Account created.")


if __name__ == "__main__":
    main()
