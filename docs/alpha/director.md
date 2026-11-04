# Памятка режиссёра — день Alpha

> Кому: человек у ноутбука эфира (панель + Agent; на Fake — без живого OBS).  
> Общий день: [ALPHA-RUNBOOK.md](../ALPHA-RUNBOOK.md) · production hub: [PRODUCTION-RUNBOOK.md](../PRODUCTION-RUNBOOK.md) · OBS-сцены: [templates/README.md](../../apps/director-agent/templates/README.md).

---

## Что открыть

1. Ссылку режиссёра от организатора → `/director/{матч}?token=…` (обычно порт `5174`). Без приглашения сцены не переключатся (вход в админку в том же браузере тоже подходит).
2. **Agent** на той же машине (или рядом), привязанный к этому матчу.

### Alpha на Fake (основной путь)

```text
cd apps/director-agent
# .env: STK_MATCH_ID, STK_AGENT_TOKEN (как в корневом .env)
go run ./cmd/agent --fake-obs
# или: .\stk-director-agent.exe --fake-obs --match <MATCH_ID>
```

Живой OBS не обязателен для приёмки Fake. Когда понадобится реальный OBS — шесть имён сцен, два источника CS на `ingame`, WebSocket: [templates/README.md](../../apps/director-agent/templates/README.md).

---

## На панели режиссёра

| Блок | Зачем |
|------|--------|
| Сцены | Крупные кнопки + клавиши **1–6**. Главное действие пульта |
| Карточки игроков | **Скрыть** / **Авто (закупка)** / **Всегда**. Авто — только в закупке |
| MVP раунда | Авто-MVP вкл по умолчанию; **Скрыть MVP** не прячет победу стороны |
| Предупреждения | Только если агент/OBS не на связи или судья объявил паузу |
| Проблемы | Список только «сломанных» частей эфира |
| Дополнительно | Табло, чек-лист задержки Twitch, короткий журнал — свёрнуто по умолчанию |

Контракты: [BROADCAST-HEALTH.md](../BROADCAST-HEALTH.md) · [BROADCAST-DELAY.md](../BROADCAST-DELAY.md).  
Выездной эфир (другой город, ноутбук комментаторов, два VPS): [TOURNAMENT-BROADCAST.md](../TOURNAMENT-BROADCAST.md).

### Глаз на `ingame` (один ПК vs выезд)

Панель всегда шлёт сцену **`ingame`**. В OBS на этой сцене два источника: **CS2 local** (захват окна) и **CS2 remote** (SRT `cs2/…`). Включи глаз у одного, выключи у другого. Сцену `ingame-remote` не заводить — Agent её не найдёт.

| Режим | Глаз вкл | Задержка `/watch` | Соцсети |
|-------|----------|-------------------|---------|
| Один ПК | `CS2 local` | 0–1 с | минута Stream Delay |
| Выезд | `CS2 remote` | база ~5 с | база + минута |

Минуту и базу панель **не** выставляет.

---

## Чек-лист перед «эфиром»

- [ ] Панель открылась по ссылке организатора
- [ ] Agent запущен с `--fake-obs` (или с паролем OBS)
- [ ] В «Состоянии эфира» агент не «Нет связи»
- [ ] Смена сцены доходит до overlay (`/overlay/{матч}`)
- [ ] Картинка overlay: студенческий «campus» вид (бирюза/янтарь или брендинг), watermark на месте
- [ ] На сцене «Игра» табло сверху не мешает центру кадра; счёт обновляется заметно
- [ ] В закупке карточки состава слева и справа (Авто); в раунде прячутся, пока не «Всегда»
- [ ] После раунда победа стороны на месте; MVP рядом, не вместо неё
- [ ] Чек-лист задержки просмотрен (на live Twitch — Stream Delay ~90–120 с в OBS → Дополнительно)

На live Twitch Agent **не** включает задержку сам — только ты в OBS ([templates §6](../../apps/director-agent/templates/README.md)).

---

## Реальное видео комментаторам (канон — WHIP)

Для Alpha Fake GATE это **не обязательно**. На матч-день:

1. Подними MediaMTX: `docker compose --profile whip up -d mediamtx` ([infra/mediamtx](../../infra/mediamtx/README.md)).
2. Agent — **только сцены** (реальный OBS). **Не** нужен `--live-webrtc` / Virtual Camera / FFmpeg.
3. Возьми WHIP URL + bearer: `POST /api/v1/matches/{id}/whip-publish` (логин организатора).
4. OBS → Settings → Stream → Service **WHIP** → Server = `whip_url`, Bearer = token → **Start Streaming**.  
   Twitch — **отдельный** выход (Stream Delay только на Twitch).
5. Ссылка комментатора `/watch?token=…` (по умолчанию WHEP). В OBS на WHIP — **mix-minus**: звук CS, без микрофонов комментаторов. Кнопка «Включить звук» на `/watch`. Репетиция Fake: `?media=fake` + Agent `--fake-webrtc` — **без** звука.

Подробности: [Agent README §4d](../../apps/director-agent/README.md) · [WEBRTC-CONTRACT](../WEBRTC-CONTRACT.md) · трек [ALPHA-LIVE-TRACKS](../ALPHA-LIVE-TRACKS.md) (`live_whip`) · smoke [TZ011-OWNER-SMOKE](../../workers/developer/notes/TZ011-OWNER-SMOKE.md).

| Симптом | Что сделать |
|---------|-------------|
| «Режиссёр ещё не начал эфир (WHIP)» | Start Streaming в OBS; проверь MediaMTX / path `stk/<matchId>` |
| 401/403 на WHIP | Обнови bearer из `whip-publish` |
| Нет звука на `/watch` (live) | В OBS на WHIP есть аудио CS? Mix-minus без миков кастеров. Нажми «Включить звук». Fake `?media=fake` звука не даёт. |
| Нужен старый VC-путь | Legacy `--live-webrtc` (deprecated) — только отладка |

---

## Если что-то не так

Полная таблица: [PRODUCTION-RECOVERY.md](../PRODUCTION-RECOVERY.md).

| Симптом | Что сделать |
|---------|-------------|
| Агент / OBS «Нет связи» | Перезапусти Agent; проверь `STK_AGENT_TOKEN` и id матча |
| Сцена в панели есть, в OBS нет | Имена сцен в OBS должны совпадать один в один (регистр) |
| Overlay пустой / старый | Обнови Browser Source; открой `/overlay/{матч}` напрямую |
| Не уверен в стенде | [organizer.md](organizer.md) · `.\scripts\alpha-dry-run.ps1` |

Судье отдельная ссылка — [judge.md](judge.md). Тебе достаточно видеть статус разбора в журнале / на панели.
