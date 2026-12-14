import asyncio
from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.sse import EventSourceResponse, ServerSentEvent
from starlette.concurrency import run_in_threadpool

from app.db import SessionLocal
from app.live import hub, seats_snapshot, viewers
from app.models import Event

router = APIRouter(prefix="/api/live", tags=["Реальное время"])


def load_snapshot() -> list[dict]:
    with SessionLocal() as session:
        return seats_snapshot(session)


def existing_event(event_id: int) -> int:
    """Проверяем id до начала потока: после первого yield ответ уже не поменять."""
    with SessionLocal() as session:
        if session.get(Event, event_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Мероприятие не найдено")
    return event_id


@router.get("/seats", response_class=EventSourceResponse, summary="Поток свободных мест")
async def seats_stream() -> AsyncIterable[ServerSentEvent]:
    subscription = hub.subscribe()
    try:
        snapshot = await run_in_threadpool(load_snapshot)
        yield ServerSentEvent(event="snapshot", data=snapshot, retry=3000)
        while not (subscription.dropped and subscription.queue.empty()):
            payload = await subscription.queue.get()
            yield ServerSentEvent(event="seats", raw_data=payload)
    finally:
        hub.unsubscribe(subscription)


@router.get(
    "/events/{event_id}/viewers",
    response_class=EventSourceResponse,
    responses={404: {"description": "Мероприятие не найдено"}},
    summary="Поток «Сейчас смотрят»",
)
async def viewers_stream(
    request: Request,
    event_id: Annotated[int, Depends(existing_event)],
) -> AsyncIterable[ServerSentEvent]:
    subscription = viewers.subscribe(event_id)
    try:
        # Снимок нужен и при первом подключении, и после возвращения на вкладку:
        # пока поток был закрыт, число могло измениться.
        yield ServerSentEvent(
            event="viewers",
            data={"event_id": event_id, "viewers": viewers.count(event_id)},
            retry=3000,
        )
        while True:
            # Браузер закрывает вкладку штатно (FIN), запись в сокет при этом
            # не падает. Поэтому спрашиваем ASGI о разрыве явно.
            if await request.is_disconnected():
                break
            try:
                payload = await asyncio.wait_for(subscription.queue.get(), timeout=3)
            except TimeoutError:
                if await request.is_disconnected():
                    break
                # Комментарий-пинг не даёт прокси закрыть простаивающий поток.
                yield ServerSentEvent(comment="ping")
                continue
            yield ServerSentEvent(event="viewers", raw_data=payload)
    finally:
        viewers.unsubscribe(event_id, subscription)
