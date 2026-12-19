-- 1. Клубы и число их опубликованных мероприятий.
--    Клубы без опубликованных мероприятий тоже попадают в результат с нулём.
--    Сортировка — по числу опубликованных по убыванию.
SELECT c.name,
       count(e.id) FILTER (WHERE e.status = 'published') AS published
FROM clubs c
         LEFT JOIN events e ON e.club_id = c.id
GROUP BY c.id, c.name
ORDER BY published DESC, c.name;

-- 2. Организаторы и клубы, которые они ведут, — одной строкой через запятую,
--    названия клубов по алфавиту.
SELECT u.full_name,
       string_agg(c.name, ', ' ORDER BY c.name) AS clubs
FROM users u
         JOIN club_organizers co ON co.user_id = u.id
         JOIN clubs c ON c.id = co.club_id
WHERE u.role = 'organizer'
GROUP BY u.id, u.full_name
ORDER BY u.full_name;

-- 3. Активные студенты: пользователи с двумя и более активными записями.
SELECT u.full_name,
       count(*) AS count
FROM users u
         JOIN registrations r ON r.user_id = u.id AND r.status = 'active'
GROUP BY u.id, u.full_name
HAVING count(*) >= 2
ORDER BY u.full_name;

-- 4. Загрузка аудиторий в ноябре 2026.
--    Считаются мероприятия на модерации и опубликованные, отменённые — нет.
--    Аудитория без мероприятий попадает в результат с нулём.
--    Часы — с двумя знаками после запятой; интервал обрезается границами месяца.
SELECT r.name,
       round(coalesce(sum(
               extract(epoch FROM (
                   least(e.ends_at, timestamptz '2026-12-01 00:00+07')
                   - greatest(e.starts_at, timestamptz '2026-11-01 00:00+07')
               )) / 3600
           ) FILTER (WHERE e.id IS NOT NULL), 0), 2) AS hours
FROM rooms r
         LEFT JOIN events e
                   ON e.room_id = r.id
                       AND e.status IN ('pending', 'published')
                       AND e.starts_at < timestamptz '2026-12-01 00:00+07'
                       AND e.ends_at > timestamptz '2026-11-01 00:00+07'
GROUP BY r.id, r.name
ORDER BY hours DESC, r.name;

-- 5. Мероприятия с тегом «IT» по времени начала.
SELECT e.id, e.title, e.starts_at
FROM events e
         JOIN event_tags et ON et.event_id = e.id
         JOIN tags t ON t.id = et.tag_id
WHERE t.name = 'IT'
ORDER BY e.starts_at;
