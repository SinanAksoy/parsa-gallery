import re
from typing import Annotated, Literal

from argon2 import PasswordHasher, Type
from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator
from sqlalchemy import text

Role = Literal["owner", "friend"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254)]
hasher = PasswordHasher(type=Type.ID)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AccountIdentity(Input):
    email: Email
    role: Role

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        if not re.fullmatch(r"[^\s@]+@[^\s@]+", value):
            raise ValueError("Invalid email")
        return value.lower()


class Credentials(AccountIdentity):
    password: Annotated[str, StringConstraints(min_length=1, max_length=256)]


class NewAccount(Credentials):
    name: Name
    password: Annotated[str, StringConstraints(min_length=12, max_length=256)]


class Visitor(Input):
    name: Name


def provision(engine, account):
    password_hash = hasher.hash(account.password)
    with engine.begin() as connection:
        connection.execute(text("""
            INSERT INTO users (email, display_name, role, password_hash)
            VALUES (:email, :name, :role, :password_hash)
        """), {"email": account.email, "name": account.name,
               "role": account.role, "password_hash": password_hash})
