"""seats notifications from database triggers

Revision ID: d8e9f0a1b2c3
Revises: 7222c5e25ea9
Create Date: 2026-12-14 15:00:00.000000

Уведомления о свободных местах теперь отправляет сама база. Это ловит и
изменения из psql: API не единственный писатель в таблицы events/registrations.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "d8e9f0a1b2c3"
down_revision: Union[str, Sequence[str], None] = "7222c5e25ea9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


FUNCTION = """
CREATE OR REPLACE FUNCTION notify_seats_change() RETURNS trigger AS $$
DECLARE
    v_event_id bigint;
    v_status text;
    v_free integer;
    v_capacity integer;
BEGIN
    IF TG_TABLE_NAME = 'events' THEN
        v_event_id := NEW.id;
    ELSE
        v_event_id := NEW.event_id;
    END IF;

    SELECT e.status,
           e.capacity - count(r.id) FILTER (WHERE r.status = 'active'),
           e.capacity
      INTO v_status, v_free, v_capacity
      FROM events e
      LEFT JOIN registrations r ON r.event_id = e.id
     WHERE e.id = v_event_id
     GROUP BY e.id;

    IF v_status IS DISTINCT FROM 'published' THEN
        v_free := 0;
    END IF;

    PERFORM pg_notify('seats', json_build_object(
        'event_id', v_event_id,
        'free_seats', GREATEST(COALESCE(v_free, 0), 0),
        'status', v_status,
        'capacity', v_capacity
    )::text);

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    op.execute(FUNCTION)
    op.execute(
        """
        CREATE TRIGGER events_seats_notify
        AFTER INSERT OR UPDATE OF capacity, status ON events
        FOR EACH ROW EXECUTE FUNCTION notify_seats_change();
        """
    )
    op.execute(
        """
        CREATE TRIGGER registrations_seats_notify
        AFTER INSERT OR UPDATE OF status ON registrations
        FOR EACH ROW EXECUTE FUNCTION notify_seats_change();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS registrations_seats_notify ON registrations;")
    op.execute("DROP TRIGGER IF EXISTS events_seats_notify ON events;")
    op.execute("DROP FUNCTION IF EXISTS notify_seats_change();")
