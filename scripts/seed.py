"""Seed the database with the simulated service A."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db.models import Service  # noqa: E402
from app.db.session import SessionLocal, init_db  # noqa: E402


def main() -> None:
    init_db()
    with SessionLocal() as db:
        existing = db.query(Service).filter(Service.name == "service_a").first()
        if existing is not None:
            print(f"[seed] service_a already exists (id={existing.id})")
            return
        service = Service(
            name="service_a",
            base_url="http://localhost:8101",
            description="Simulated AI service A (Iris logistic regression)",
            service_type="ai",
            enabled=True,
        )
        db.add(service)
        db.commit()
        db.refresh(service)
        print(f"[seed] created service_a (id={service.id}, url={service.base_url})")


if __name__ == "__main__":
    main()