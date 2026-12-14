import asyncio
import json
import logging
from dataclasses import dataclass, field

import psycopg
from sqlalchemy import select, make_url
from sqlalchemy.orm import Session

from app.db import DATABASE_URL
from app.models import FREE_SEATS, Event

CHANNEL = "seats"
logger= logging.getLogger("app.live")

LISTEN_DSN = make_url(DATABASE_URL).set(drivername="postgresql").render_as_string(hide_password=False)

def seats_snapshot(session: Session) -> list[dict]:
    rows = session.execute(
        select(Event.id, FREE_SEATS, Event.status, Event.capacity)
    ).all()
    return [
        {
            "event_id": event_id,
            "free_seats": free if status == "published" else 0,
            "status": status,
            "capacity": capacity,
        }
        for event_id, free, status, capacity in rows
    ]

@dataclass(eq=False)
class Subscription:
    queue: asyncio.Queue[str] = field(default_factory=lambda: asyncio.Queue(maxsize=100))
    dropped: bool = False


class ViewersHub:
    """Счётчики зрителей мероприятия в памяти процесса.

    Места живут в PostgreSQL, поэтому их видят все процессы. Зрители — это
    подключения к конкретному процессу API, поэтому счётчик локальный.
    """

    def __init__(self) -> None:
        self._rooms: dict[int, set[Subscription]] = {}

    def count(self, event_id: int) -> int:
        return len(self._rooms.get(event_id, ()))

    def subscribe(self, event_id: int) -> Subscription:
        subscription = Subscription()
        self._rooms.setdefault(event_id, set()).add(subscription)
        logger.info("viewers: + event=%s count=%s", event_id, self.count(event_id))
        # Новому зрителю счётчик придёт снимком, остальным — этим событием.
        self._publish(event_id, exclude=subscription)
        return subscription

    def unsubscribe(self, event_id: int, subscription: Subscription) -> None:
        room = self._rooms.get(event_id)
        if room is None:
            return
        room.discard(subscription)
        logger.info("viewers: - event=%s count=%s", event_id, self.count(event_id))
        if room:
            self._publish(event_id)
        else:
            self._rooms.pop(event_id, None)

    def _publish(self, event_id: int, exclude: Subscription | None = None) -> None:
        payload = json.dumps({"event_id": event_id, "viewers": self.count(event_id)})
        for subscription in list(self._rooms.get(event_id, ())):
            if subscription is exclude:
                continue
            try:
                subscription.queue.put_nowait(payload)
            except asyncio.QueueFull:
                pass



class SeatsHub:

    def __init__(self) -> None:
        self._subscriptions: set[Subscription] = set()

    @property
    def size(self) -> int:
        return len(self._subscriptions)

    def subscribe(self) -> Subscription:
        subscription = Subscription()
        self._subscriptions.add(subscription)
        return subscription

    def unsubscribe(self, subscription: Subscription) -> None:
        self._subscriptions.discard(subscription)

    def publish(self, payload: str) -> None:
        for subscription in list(self._subscriptions):
            try:
                subscription.queue.put_nowait(payload)
            except asyncio.QueueFull:
                subscription.dropped = True
                self._subscriptions.discard(subscription)

    async def listen(self) -> None:
        """Одно соединение LISTEN на весь процесс. Оборвалось — через 2 секунды заново."""
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(LISTEN_DSN, autocommit=True) as conn:
                    await conn.execute(f"LISTEN {CHANNEL}")
                    logger.info("live: слушаю канал %s", CHANNEL)
                    async for notify in conn.notifies():
                        self.publish(notify.payload)
            except psycopg.OperationalError as exc:
                logger.warning("live: нет соединения с базой (%s), повтор через 2 с", exc)
                await asyncio.sleep(2)

hub = SeatsHub()
viewers = ViewersHub()