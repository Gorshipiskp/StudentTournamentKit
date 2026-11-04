# Роль: VPS-A (платформа + MediaMTX)

**Не** поднимай контейнер MySQL в бою — база на Timeweb, `MYSQL_HOST` в `.env` ≠ `mysql`.

## Подъём (Linux, из клона репо)

```bash
cd /path/to/BestCSTournaments
git pull
./docs/launch/run/vps-a-broadcast-up.sh
```

Или вручную:

```bash
cd /path/to/BestCSTournaments
docker compose --env-file .env -f infra/platform/docker-compose.yml -f infra/platform/docker-compose.broadcast.yml up -d --build
```

## Миграции (если нужно вручную)

```bash
cd /path/to/BestCSTournaments/apps/api
# MYSQL_* из .env
python -m alembic upgrade head
```

## Проверка

```bash
curl -sS https://ВАШ_ДОМЕН/health
curl -sS https://ВАШ_ДОМЕН/ready
```

Подробнее: [infra/platform/README.md](../../../infra/platform/README.md) · [UPDATE.md](../../UPDATE.md).
