# web-ois-01-2026
Web-ориентированные информационные системы

## Запуск через Docker Compose

В свежем клоне ветки `hw-08`

```bash
cp .env.example .env
docker compose up -d --wait db
docker compose build api web
docker compose run --rm --no-deps api alembic upgrade head
docker compose run --rm --no-deps api python -m app.seed
docker compose up -d api web
```

После запуска откройте [афишу](http://localhost:3000) и [Swagger](http://localhost:8000/docs).
Откройте одно мероприятие в двух окнах. Проверьте счётчик зрителей, затем закройте одно окно.
В оставшемся окне счётчик должен уменьшиться. Для остановки выполните `docker compose down`.
