# Роль: VPS-B (игровой сервер CS2)

**День матча** — после того, как организатор зарегистрировал сервер и assign на матч.

## Старт

```bash
cd /path/to/BestCSTournaments
./docs/launch/run/vps-b-cs2-up.sh
```

Или:

```bash
cd /path/to/BestCSTournaments
./scripts/cs2-up.sh
```

В окружении должны быть (см. `.env` на VPS): `PLATFORM_URL`, `CS2_WEBHOOK_SECRET`, `STK_SERVER_ID`, пути к CS2.

## Первичная установка (не каждый матч)

```bash
./scripts/deploy-cs2.sh --dry-run
./scripts/install-linux-cs2-plugins.sh --dry-run
# на VPS после steamcmd app_update 730:
sudo ./scripts/deploy-cs2.sh --yes
```

Полный чеклист: [infra/game-server/README.md](../../../infra/game-server/README.md).

## Windows DS у владельца

Не VPS-B — используй [scenariy-b-live-cs2.md](../scenariy-b-live-cs2.md).
