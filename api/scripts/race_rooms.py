"""Гонка за аудиторию (BR-1).

Три запроса одновременно создают мероприятия в одной аудитории на одно и то же время.
Ожидается: одно мероприятие создаётся (201), остальные получают 409.

Запуск (API должен быть поднят):

    python -m scripts.race_rooms
    python -m scripts.race_rooms --base-url http://localhost:8000 --room-id 1 --club-id 1

Скрипт печатает код и тело ответа каждого запроса и считает итог.
"""
from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

TOMSK = timezone(timedelta(hours=7))


def post_event(url: str, payload: dict, barrier: Barrier) -> tuple[int, dict]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    # Все потоки ждут друг друга, чтобы запросы ушли одновременно.
    barrier.wait()
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read() or b"null")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"null")


def main() -> None:
    parser = argparse.ArgumentParser(description="Гонка трёх запросов за одну аудиторию")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--room-id", type=int, default=1)
    parser.add_argument("--club-id", type=int, default=1)
    parser.add_argument("--requests", type=int, default=3, help="Сколько запросов запустить одновременно")
    parser.add_argument("--days", type=int, default=60, help="Через сколько дней от сегодняшнего дня")
    args = parser.parse_args()

    starts_at = (datetime.now(TOMSK) + timedelta(days=args.days)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )
    payload = {
        "title": "Гонка за аудиторию",
        "description": "Три одновременных запроса на одну аудиторию и время",
        "club_id": args.club_id,
        "room_id": args.room_id,
        "starts_at": starts_at.isoformat(),
        "ends_at": (starts_at + timedelta(hours=2)).isoformat(),
        "capacity": 10,
    }

    url = f"{args.base_url.rstrip('/')}/api/events"
    barrier = Barrier(args.requests)
    with ThreadPoolExecutor(max_workers=args.requests) as pool:
        results = list(pool.map(lambda _: post_event(url, payload, barrier), range(args.requests)))

    created = 0
    messages: dict[str, int] = {}
    for index, (code, body) in enumerate(results, start=1):
        detail = body.get("detail") if isinstance(body, dict) else body
        print(f"Запрос {index}: {code} — {detail}")
        if code == 201:
            created += 1
        elif isinstance(detail, str):
            messages[detail] = messages.get(detail, 0) + 1

    print(f"\nСоздано мероприятий: {created} из {args.requests}")
    if messages:
        print("Тексты ошибок 409:")
        for text, count in messages.items():
            print(f"  {count}× {text}")


if __name__ == "__main__":
    main()
