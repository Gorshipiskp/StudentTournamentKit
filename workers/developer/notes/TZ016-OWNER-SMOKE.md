# TZ016 — Owner smoke (≤ 10 мин)

> Выездной эфир: картинка CS может быть не на ПК с OBS. Один ПК владельца остаётся полным стендом.  
> ТЗ: [tasks/016_REMOTE-BROADCAST.md](../../../tasks/016_REMOTE-BROADCAST.md) **§5**

| Поле | Значение |
|------|----------|
| **Статус GATE** | **gate_ready** — ждёт проход @owner ниже |
| **CI Fake** | `verify.ps1` без SRT, без VPS-B, без OBS (F5) |

Сцену `ingame-remote` не заводить. Agent шлёт `ingame`. Сырой CS не публиковать в `stk/`.

---

## Подготовка (~2 мин)

1. Стенд как обычно: [dev-remote.ps1](../../../scripts/dev-remote.ps1) или Dev Desk. Overlay и пульт открываются.
2. `.\scripts\verify.ps1` на этом коммите (Fake). Живые SRT / dedicated / OBS **не** обязательны.
3. Пункты про выезд (SRT, VPS-B, Timeweb compose) — только если машины уже есть. Иначе отметь «нет стенда» и иди дальше: один ПК закрывает GATE.

Канон: [TOURNAMENT-BROADCAST.md](../../../docs/TOURNAMENT-BROADCAST.md) · шаблон OBS: [templates/README.md](../../../apps/director-agent/templates/README.md).

---

## Чеклист (= §5 ТЗ)

Отмечай по мере прохождения.

### Сначала — один ПК

- [ ] `dev-remote.ps1` и/или `live-cs2-local.ps1` как раньше: overlay и пульт живы. Game Capture на `ingame` (источник **CS2 local**). Path `cs2/` не нужен
- [ ] `.\scripts\verify.ps1` Fake OK
- [ ] `/watch?media=fake` — картинка (если Agent `--fake-webrtc`), **без** звука. Кнопки «Включить звук» нет
- [ ] Имена сцен те же шесть. На `ingame` два источника CS в коллекции; глаз только на **CS2 local**. Нет сцены `ingame-remote`
- [ ] Пульт «Задержка оверлея»: на одном ПК **0**. На выезде 2–3 с, если табличка раньше игры

### Если уже есть WHIP / OBS (не обязательно для Fake GATE)

- [ ] Кастеры на `/watch` видят **программу** (path `stk/<матч>`), не сырой CS. Звук CS — если OBS отдал дорожку на WHIP (mix-minus без их миков); кнопка «Включить звук»

### Выезд — насколько доступно (не блокирует Fake GATE)

- [ ] SRT `cs2/<матч>` принимает поток (loopback или две машины). URL: [infra/mediamtx/README.md](../../../infra/mediamtx/README.md)
- [ ] Compose боя: `docker-compose.yml` + `docker-compose.broadcast.yml` — нет контейнера mysql; в `.env` хост Timeweb, не `mysql`
- [ ] Linux: `cs2-up.sh` без `PLATFORM_URL` / `CS2_WEBHOOK_SECRET` / `STK_SERVER_ID` не стартует. Из снимка — 1–3 команды (живой VPS-B в CI не требуется)
- [ ] На `ingame` глаз на **CS2 remote** (Media Source). База ~5 с в OBS, не минута Twitch. Панель по-прежнему шлёт `ingame`

---

## После прохода (@owner)

1. Галочки в этом файле (выезд можно оставить открытым, если машин не было — напиши одной строкой)
2. `tasks/016_REMOTE-BROADCAST.md` → статус **done**
3. Коммиты только @owner
