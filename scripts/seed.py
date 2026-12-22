"""Seed the database with the two simulated AI services and default users."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.models import Service, User  # noqa: E402
from app.db.session import SessionLocal, init_db  # noqa: E402

SERVICES = [
    {
        "name": "service_a",
        "base_url": "http://localhost:8101",
        "description": "Simulated AI service A (Iris logistic regression)",
        "service_type": "ai",
    },
    {
        "name": "service_b",
        "base_url": "http://localhost:8102",
        "description": "Simulated AI service B (spam/ham text classifier)",
        "service_type": "ai",
    },
]


def seed_users(db) -> None:
    users = [
        (settings.default_admin_username, settings.default_admin_password, "admin"),
        (settings.default_viewer_username, settings.default_viewer_password, "viewer"),
    ]
    for username, password, role in users:
        existing = db.query(User).filter(User.username == username).first()
        if existing is not None:
            print(
                f"[seed] user {username} already exists "
                f"(id={existing.id}, role={existing.role})"
            )
            continue
        user = User(
            username=username,
            hashed_password=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        print(f"[seed] created user {username} (id={user.id}, role={user.role})")


def seed_services(db) -> None:
    for definition in SERVICES:
        existing = db.query(Service).filter(Service.name == definition["name"]).first()
        if existing is not None:
            print(f"[seed] {definition['name']} already exists (id={existing.id})")
            continue
        service = Service(
            name=definition["name"],
            base_url=definition["base_url"],
            description=definition["description"],
            service_type=definition["service_type"],
            enabled=True,
        )
        db.add(service)
        db.commit()
        db.refresh(service)
        print(
            f"[seed] created {definition['name']} "
            f"(id={service.id}, url={service.base_url})"
        )


def main() -> None:
    init_db()
    with SessionLocal() as db:
        seed_users(db)
        seed_services(db)


if __name__ == "__main__":
    main()