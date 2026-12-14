import math
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, status, HTTPException, Response, Request
from sqlalchemy import select, func, delete
from sqlalchemy.exc import IntegrityError

from app.auth import CurrentUser
from app.schemas import ErrorResponse, UserRead, RegisterRequest, LoginRequest, PasswordChangeRequest
from app.db import SessionDep, violated_constraint
from app.models import User, AuthSession, LoginAttempt
from app.security import (
    hash_password,
    verify_password,
    new_session_token,
    token_digest,
    SESSION_TTL, SESSION_COOKIE, COOKIE_SECURE
)

router = APIRouter(prefix="/api/auth", tags=["Вход"])

UNAUTHORIZED = {401: {"model": ErrorResponse, "description": "Не выполнен вход"}}

LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_LIMIT = 5


def recent_attempts(session, email: str) -> list[datetime]:
    """Метки времени неудачных попыток за последние 15 минут, по возрастанию."""
    return list(
        session.scalars(
            select(LoginAttempt.attempted_at)
            .where(
                LoginAttempt.email == email,
                LoginAttempt.attempted_at > datetime.now(timezone.utc) - LOGIN_WINDOW,
            )
            .order_by(LoginAttempt.attempted_at)
        ).all()
    )


def too_many_attempts(attempts: list[datetime]) -> HTTPException | None:
    """429, если попыток уже 5 и больше. N — через сколько минут освободится слот."""
    if len(attempts) < LOGIN_LIMIT:
        return None
    release_at = attempts[len(attempts) - LOGIN_LIMIT] + LOGIN_WINDOW
    minutes = max(1, math.ceil((release_at - datetime.now(timezone.utc)).total_seconds() / 60))
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        f"Слишком много попыток, попробуйте через {minutes} минут",
    )

@router.post(
    "/resister",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorResponse, "description": "Email уже зарегистрирован"}},
    summary="Регистрация студента",
)
def register(payload: RegisterRequest, session: SessionDep):
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if violated_constraint(exc) == "users_email_key":
            raise HTTPException(status.HTTP_409_CONFLICT, "Этот email уже зарегистрирован") from exc
        raise
    return user

@router.post(
    "/login",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse, "description": "Неверный логин или пароль"},
        429: {"model": ErrorResponse, "description": "Больше 5 неудачных попыток за 15 минут"},
    },
    summary="Вход",
    description="Не больше 5 неудачных попыток на email за 15 минут. Шестая — 429, "
    "даже если пароль верный.",
)
def login(payload: LoginRequest, response: Response, session: SessionDep):
    email = payload.email.strip().lower()

    throttled = too_many_attempts(recent_attempts(session, email))
    if throttled is not None:
        raise throttled

    user = session.scalars(
        select(User).where(func.lower(User.email) == email)
    ).first()
    if not verify_password(user.password_hash if user else None, payload.password):
        session.add(LoginAttempt(email=email))
        session.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный email или пароль")
    if not user.is_active:
        session.add(LoginAttempt(email=email))
        session.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный email или пароль")

    # Успешный вход не удаляет прежние неудачные попытки: они истекают сами за 15 минут.
    token = new_session_token()
    session.add(
        AuthSession(
            token_hash=token_digest(token),
            user=user,
            expires_at=datetime.now(timezone.utc) + SESSION_TTL,
        )
    )
    session.commit()

    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_TTL.total_seconds()),
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax"
    )

    return user

@router.post(
    "/loguot",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=UNAUTHORIZED,
    summary="Выход"
)
def logout(request: Request, response: Response, user: CurrentUser, session: SessionDep):
    token = request.cookies.get(SESSION_COOKIE, "")
    session.execute(delete(AuthSession).where(AuthSession.token_hash == token_digest(token)))
    session.commit()
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=COOKIE_SECURE, samesite="lax")

@router.post(
    "/password",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        **UNAUTHORIZED,
        400: {"model": ErrorResponse, "description": "Старый пароль неверен"},
        422: {"model": ErrorResponse, "description": "Новый пароль короче 15 символов"},
    },
    summary="Сменить пароль",
    description="Проверяет старый пароль, сохраняет новый хеш Argon2 и удаляет все остальные сессии "
    "пользователя. Текущая сессия продолжает работать.",
)
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
):
    if not verify_password(user.password_hash, payload.old_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Старый пароль неверен")

    user.password_hash = hash_password(payload.new_password)
    current_token = request.cookies.get(SESSION_COOKIE, "")
    session.execute(
        delete(AuthSession).where(
            AuthSession.user_id == user.id,
            AuthSession.token_hash != token_digest(current_token),
        )
    )
    session.commit()


@router.get("/me", response_model=UserRead, responses=UNAUTHORIZED, summary="Кто я")
def me(user: CurrentUser):
    return user
