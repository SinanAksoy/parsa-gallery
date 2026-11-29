import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from backend.accounts import NewAccount, provision
from backend.database import check_schema, migrate, open_database


def main():
    parser = argparse.ArgumentParser(description="Manage the private gallery database.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate")
    create = commands.add_parser("create-account")
    create.add_argument("role", choices=["owner", "friend"])
    args = parser.parse_args()
    engine = open_database(initialize=args.command == "migrate")
    try:
        if args.command == "migrate":
            migrate(engine)
            return
        check_schema(engine)
        email = input("Email: ")
        name = input("Display name: ")
        password = getpass("Password (12–256 characters): ")
        if password != getpass("Confirm password: "):
            parser.exit(1, "Passwords differ.\n")
        provision(engine, NewAccount(role=args.role, email=email, name=name, password=password))
    except ValidationError:
        parser.exit(1, "Invalid name, email or password length.\n")
    except IntegrityError:
        parser.exit(1, "Email already provisioned or an owner already exists.\n")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
