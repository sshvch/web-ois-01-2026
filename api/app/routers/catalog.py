from fastapi import APIRouter, HTTPException, Response, status

from app import storage
from app.schemas import Club, ClubCreate, ErrorResponse, Room

router = APIRouter(prefix="/api", tags=["Справочники"])

NOT_FOUND = {404: {"model": ErrorResponse, "description": "Клуб не найден"}}
CONFLICT = {
    409: {"model": ErrorResponse, "description": "Клуб с таким названием уже есть"}
}


def find_by_name(name: str, exclude_id: int | None = None) -> dict | None:
    """Клуб с таким названием без учёта регистра, кроме исключённого id."""
    normalized = name.casefold()
    for club in storage.CLUBS.values():
        if club["id"] != exclude_id and club["name"].casefold() == normalized:
            return club
    return None


def get_club_or_404(club_id: int) -> dict:
    club = storage.CLUBS.get(club_id)
    if club is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Клуб с id={club_id} не найден")
    return club


@router.get("/clubs", response_model=list[Club], summary="Клубы", description="Все клубы по алфавиту.")
def list_clubs():
    return sorted(storage.CLUBS.values(), key=lambda club: club["name"])


@router.get(
    "/clubs/{club_id}",
    response_model=Club,
    responses=NOT_FOUND,
    summary="Один клуб",
    description="Клуб по идентификатору. Если клуба нет — 404 с понятным `detail`.",
)
def get_club(club_id: int):
    return get_club_or_404(club_id)


@router.post(
    "/clubs",
    response_model=Club,
    status_code=status.HTTP_201_CREATED,
    responses={
        **CONFLICT,
        422: {"model": ErrorResponse, "description": "Название должно содержать от 2 до 100 символов"},
    },
    summary="Создать клуб",
    description="Название обрезается по краям и проверяется на уникальность без учёта регистра.",
)
def create_club(payload: ClubCreate):
    if find_by_name(payload.name) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Клуб «{payload.name}» уже существует")
    club = {"id": storage.next_club_id(), "name": payload.name}
    storage.CLUBS[club["id"]] = club
    return club


@router.patch(
    "/clubs/{club_id}",
    response_model=Club,
    responses={**NOT_FOUND, **CONFLICT, 422: {"model": ErrorResponse, "description": "Некорректный id или название"}},
    summary="Переименовать клуб",
    description="Меняет название клуба. Занятое название (без учёта регистра) даёт 409.",
)
def rename_club(club_id: int, payload: ClubCreate):
    club = get_club_or_404(club_id)
    if find_by_name(payload.name, exclude_id=club_id) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Клуб «{payload.name}» уже существует")
    club["name"] = payload.name
    return club


@router.delete(
    "/clubs/{club_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        **NOT_FOUND,
        422: {"model": ErrorResponse, "description": "Некорректный id"},
        409: {"model": ErrorResponse, "description": "У клуба есть мероприятия — удалить нельзя"},
    },
    summary="Удалить клуб",
    description="Удаляет клуб без мероприятий. Если мероприятия есть — 409 со счётом.",
)
def delete_club(club_id: int):
    get_club_or_404(club_id)
    events_count = sum(1 for event in storage.EVENTS.values() if event["club_id"] == club_id)
    if events_count:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Количество мероприятий клуба: {events_count}. Сначала удалите или перенесите их",
        )
    del storage.CLUBS[club_id]
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/rooms", response_model=list[Room], summary="Аудитории", description="Все аудитории по названию.")
def list_rooms():
    return sorted(storage.ROOMS.values(), key=lambda room: room["name"])
