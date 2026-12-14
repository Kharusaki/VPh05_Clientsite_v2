"""Скрипт для ручного создания/удаления тестовых лидов.

Запуск внутри контейнера backend:
  docker compose exec backend python scripts/seed_test_leads.py seed
  docker compose exec backend python scripts/seed_test_leads.py clear

Скрипт создаёт 10 заявок:
  - 4 горячих (разные критерии)
  - 3 тёплых
  - 3 холодных

Удаление затрагивает только записи с маркером [ТЕСТОВЫЕ ДАННЫЕ].
"""

from __future__ import annotations

import argparse
import os
import sys

# Позволяет запускать скрипт как из /app, так и из корня проекта.
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "backend"))
for path in (CURRENT_DIR, BACKEND_DIR, "/app"):
    if path not in sys.path and os.path.exists(path):
        sys.path.insert(0, path)

from core.database import SessionLocal, init_db  # noqa: E402
from core.test_data import clear_test_data, seed_test_data  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed or clear test leads")
    parser.add_argument("action", choices=["seed", "clear"], help="Action to perform")
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        if args.action == "seed":
            result = seed_test_data(db)
            print(f"Создано тестовых заявок: {result['created']}")
            print(f"IDs: {result['application_ids']}")
        else:
            result = clear_test_data(db)
            print(f"Удалено тестовых заявок: {result['deleted']}")
            print(f"IDs: {result['application_ids']}")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
