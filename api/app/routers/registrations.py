from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.db import SessionDep, violated_constraint
from app.models import Event, Registration, User
from app.schemas import ErrorResponse, RegistrationRead

router = APIRouter(prefix="/api/events/{event_id}/registrations", tags=["Записи"])

NOT_FOUND = {404: {"model": ErrorResponse, "description": "Мероприятие или активная запись не найдены"}}
CONFLICT = {409: {"model": ErrorResponse, "description": "Нарушено бизнес-правило (BR-3, BR-4, BR-5)"}}


@router.post(
    "/{user_id}",
    response_model=RegistrationRead,
    status_code=status.HTTP_201_CREATED,
    responses={**NOT_FOUND, **CONFLICT},
    summary="Записаться (временно, пока нет входа)",
    description="Путь с `user_id` временный: когда появится вход, он станет `/registrations/me`.",
)
def register(event_id: int, user_id: int, session: SessionDep):
    event = session.get(Event, event_id, with_for_update=True)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Мероприятие не найдено")
    if session.get(User, user_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Пользователь не найден")
    if event.status != "published":
        raise HTTPException(status.HTTP_409_CONFLICT, "Запись открыта только на опубликованные мероприятия")
    if event.starts_at <= datetime.now(timezone.utc):
        raise HTTPException(status.HTTP_409_CONFLICT, "Мероприятие уже началось")

    active = select(func.count()).select_from(Registration).where(
        Registration.event_id == event_id, Registration.status == "active"
    )
    if session.scalar(active.where(Registration.user_id == user_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Пользователь уже записан на это мероприятие")
    if session.scalar(active) >= event.capacity:
        raise HTTPException(status.HTTP_409_CONFLICT, "Свободных мест нет")

    registration = Registration(event_id=event_id, user_id=user_id)
    session.add(registration)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if violated_constraint(exc) == "registrations_one_active":
            raise HTTPException(status.HTTP_409_CONFLICT, "Пользователь уже записан на это мероприятие") from exc
        raise
    return registration


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        **NOT_FOUND,
        409: {"model": ErrorResponse, "description": "Мероприятие уже началось (BR-5)"},
    },
    summary="Отменить запись (временно, пока нет входа)",
    description="BR-5: строка не удаляется, запись получает `status = 'cancelled'`. "
    "После этого можно записаться снова.",
)
def cancel_registration(event_id: int, user_id: int, session: SessionDep):
    event = session.get(Event, event_id)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Мероприятие не найдено")

    registration = session.scalars(
        select(Registration).where(
            Registration.event_id == event_id,
            Registration.user_id == user_id,
            Registration.status == "active",
        )
    ).first()
    if registration is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Активной записи нет")
    if event.starts_at <= datetime.now(timezone.utc):
        raise HTTPException(status.HTTP_409_CONFLICT, "Мероприятие уже началось — отменить запись нельзя")

    registration.status = "cancelled"
    session.commit()
