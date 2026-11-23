"""Create or update the Compose-local administrator from environment variables.

This script is only referenced by docker-compose.local.yml. It never provides
a default password and is deliberately idempotent so ``up -d`` is repeatable.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
import uuid

from sqlalchemy import text

# ``python scripts/bootstrap_local_admin.py`` places /app/scripts first rather
# than the application root. Keep the script directly executable by Compose.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import engine
from app.core.security import hash_password


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} must be set for the local Compose bootstrap")
    return value


def main() -> int:
    username = required("LOCAL_ADMIN_USERNAME")
    password = required("LOCAL_ADMIN_PASSWORD")
    email = os.environ.get("LOCAL_ADMIN_EMAIL", "").strip() or None

    if len(password) < 12:
        raise RuntimeError("LOCAL_ADMIN_PASSWORD must contain at least 12 characters")

    with engine.begin() as connection:
        role_id = connection.scalar(
            text("SELECT id FROM roles WHERE code = 'SUPERADMIN' AND is_active = TRUE")
        )
        if role_id is None:
            raise RuntimeError("The SUPERADMIN role is missing; run Alembic first")

        user_id = connection.scalar(
            text("SELECT id FROM users WHERE LOWER(username) = LOWER(:username)"),
            {"username": username},
        )
        password_hash = hash_password(password)
        if user_id is None:
            user_id = uuid.uuid4()
            connection.execute(
                text(
                    """
                    INSERT INTO users (id, username, email, password_hash, is_active)
                    VALUES (:id, :username, :email, :password_hash, TRUE)
                    """
                ),
                {"id": user_id, "username": username, "email": email, "password_hash": password_hash},
            )
        else:
            connection.execute(
                text(
                    """
                    UPDATE users
                    SET email = :email, password_hash = :password_hash, is_active = TRUE
                    WHERE id = :id
                    """
                ),
                {"id": user_id, "email": email, "password_hash": password_hash},
            )

        connection.execute(
            text(
                """
                INSERT INTO user_roles (user_id, role_id, assigned_by)
                VALUES (:user_id, :role_id, NULL)
                ON CONFLICT (user_id, role_id) DO NOTHING
                """
            ),
            {"user_id": user_id, "role_id": role_id},
        )

    print(f"Local administrator ready: {username}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Local administrator bootstrap failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
