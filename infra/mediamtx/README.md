# MediaMTX — WHIP/WHEP комментаторам и SRT картинки CS

MediaMTX на **Platform** (Compose profile `whip`): OBS публикует WHIP, `/watch` читает WHEP. Тот же процесс принимает картинку CS по SRT на **другом** path.

| Path | Кто пишет | Кто читает | Вход |
|------|-----------|------------|------|
| `stk/<matchId>` | ПК OBS (сведённая программа) | `/watch` | WHIP + bearer из `whip-publish` |
| `cs2/<matchId>` | ПК режиссёра (сырой CS) | ПК OBS (Media Source) | SRT streamid + passphrase из `.env` |

Сырой CS в `stk/` не публиковать: кастеры должны видеть игру **вместе** с оверлеем.

Режим **одного ПК** (захват CS на той же машине, что OBS) path `cs2/` **может не использовать** — Game Capture как раньше.

**Обновление стенда / когда поднимать profile:** [docs/UPDATE.md](../../docs/UPDATE.md). Выездной эфир: [docs/TOURNAMENT-BROADCAST.md](../../docs/TOURNAMENT-BROADCAST.md).

| Что | URL (local defaults) |
|-----|----------------------|
| WHIP (OBS) | `http://127.0.0.1:8889/stk/<matchId>/whip` |
| WHEP (браузер) | `http://127.0.0.1:8889/stk/<matchId>/whep` |
| Built-in read UI | `http://127.0.0.1:8889/stk/<matchId>` |
| SRT publish (режиссёр) | `srt://<host>:8890?streamid=publish:cs2/<matchId>` |
| SRT read (ПК OBS) | `srt://<host>:8890?streamid=read:cs2/<matchId>` |
| RTSP read (запас) | `rtsp://<host>:8554/cs2/<matchId>` |
| Control API | `http://127.0.0.1:9997/v3/paths/list` |

Порт SRT по умолчанию **8890/UDP** (`MEDIAMTX_SRT_PORT`).

## Поднять

Из корня репо:

```powershell
docker compose --env-file .env -f infra/platform/docker-compose.yml --profile whip up -d mediamtx
```

Публичный ICE host (VPS / LAN): в `.env` задай `MEDIAMTX_WEBRTC_ADDITIONAL_HOSTS` (IP или DNS).

## Публиковать картинку CS (`cs2/`)

На ПК режиссёра в OBS: Сервис → Custom, сервер (без ключа WHIP):

```text
srt://<IP-VPS-A>:8890?streamid=publish:cs2/<matchId>&passphrase=<MEDIAMTX_SRT_PUBLISH_PASSPHRASE>
```

`whip-publish` для этого path **не** нужен и **не** выдаёт `cs2/`.

Если в `.env` passphrase пустой — шифрования нет (только домашняя отладка). В бою задай **10–79 символов**; то же значение — в URL. Не коммить секрет.

## Читать картинку CS на ПК OBS

Источник **Media Source**, сеть:

```text
srt://<IP-VPS-A>:8890?streamid=read:cs2/<matchId>&passphrase=<MEDIAMTX_SRT_READ_PASSPHRASE>
```

Запас без SRT-шифрования: `rtsp://<IP-VPS-A>:8554/cs2/<matchId>` — на боевом файрволе лучше не открывать 8554 наружу.

## Spike WHIP

См. [workers/developer/notes/TZ011-SPIKE.md](../../workers/developer/notes/TZ011-SPIKE.md).

Статическая WHEP-страница: [spike/whep.html](spike/whep.html).

## Секреты

- WHIP/WHEP: Bearer/JWT — **не** в этом yml для prod (Platform API). Spike открыт (`auth any`).
- SRT: passphrase только в `.env` (`MEDIAMTX_SRT_PUBLISH_PASSPHRASE` / `MEDIAMTX_SRT_READ_PASSPHRASE`). Compose передаёт их в MediaMTX как `MTX_PATHDEFAULTS_SRT*`. В `mediamtx.yml` секретов нет.
