# Broadcast Delay — контракт v1

> Публичный Twitch идёт с минутной задержкой; комментаторы **без** этой минуты (WHIP). Выездной эфир: у кастеров база ~5 с — [TOURNAMENT-BROADCAST.md](TOURNAMENT-BROADCAST.md).  
> Решение: [DECISIONS.md](DECISIONS.md) **ADR-024**.  
> Чек-лист OBS: [apps/director-agent/templates/README.md](../apps/director-agent/templates/README.md) §6.

---

## Смысл

| Поток | Задержка | Кто смотрит |
|-------|----------|-------------|
| Twitch (RTMP из OBS) | **OBS Stream Delay** (~90–120 с, как в турнире) | Зрители |
| `/watch` WHIP, один ПК | **0–1 с**, **без** минуты Twitch | Комментаторы |
| `/watch` WHIP, выезд | **база ~5 с** (шина OBS, не API), **без** минуты Twitch | Комментаторы |
| Соцсети на выезде | база + 90…120 с | Зрители |

Параметр турнира `configured_broadcast_delay_seconds` — **целевая** задержка для чек-листа режиссёра. В v1 платформа **не** читает фактическое значение из OBS (Frozen F7).

Сдвиг оверлея (счёт/MVP под картинку CS) — **другое** число на пульте: `overlay_delay_seconds`, не минута Twitch.

Переход сцен (шторка + резка OBS) идёт по тем же часам: агент ждёт `overlay_delay_seconds × 1000 + 280` мс, затем режет. Поля: [OVERLAY-CONTRACT.md](OVERLAY-CONTRACT.md) §2. Это ТЗ не двигает минуту и базу OBS.

---

## Как включить (режиссёр)

1. Открой OBS → **Настройки** → **Дополнительно** → **Задержка трансляции (Stream Delay)**.
2. Поставь значение из панели режиссёра (или ~90–120 с, если hint не задан).
3. Превью комментаторов (WHIP → `/watch`) **без** этой минутной задержки. Звук CS на `/watch` — если OBS отдал дорожку на WHIP; минута Twitch на этот поток не вешается. На выездном эфире у кастеров своя **база ~5 с** на шине сведения — не ноль и не минута Twitch ([TOURNAMENT-BROADCAST.md](TOURNAMENT-BROADCAST.md)).
4. Проверь stream key Twitch в OBS → Настройки → Трансляция.
5. Сделай пробный выход в сеть или запись и убедись, что delay включён.

Полный чек-лист: `apps/director-agent/templates/README.md` §6. Тот же текст — на `/director/{matchId}` в блоке «Задержка Twitch».

---

## Что не делает Agent (v1)

- Не выставляет Stream Delay через OBS WebSocket.
- Не гоняет FFmpeg delay-buffer (это fallback v2 по ADR-024).
- Dashboard **не** ходит в OBS напрямую (A8).

---

## API / UI

| Источник | Поле |
|----------|------|
| `tournaments.settings` | `configured_broadcast_delay_seconds` |
| `GET /api/v1/matches/{id}` | то же поле (hint для director) |
| Director UI | блок «Задержка Twitch» + чек-лист |
| Overlay / пульт | `overlay_delay_seconds` — сдвиг таблички, не Stream Delay |

---

## Вне scope v1

- Автонастройка delay из панели  
- Verified actual OBS delay  
- FFmpeg / SRS delay pipeline  
- Выездная схема (SRT, два VPS, шина ~5 с) — не этот контракт, а [TOURNAMENT-BROADCAST.md](TOURNAMENT-BROADCAST.md)
