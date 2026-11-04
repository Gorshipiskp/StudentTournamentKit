# ТЗ 016 — Выездной эфир (local + remote)

| Поле | Значение |
|------|----------|
| **Статус** | **gate_ready** (ждёт owner smoke) |
| **Owner** | @owner |
| **Исполнитель** | developer (P2–P3 эскалация devops) |
| **Этап roadmap** | Broadcast / game-server deploy |
| **Предыдущий** | TZ011 WHIP · TZ009 local CS2 · TZ015 HUD |
| **Следующий** | TZ017 переходы сцен |

**Ранбук:** [TZ016-PROMPT-RUNBOOK.md](../workers/developer/notes/TZ016-PROMPT-RUNBOOK.md) · **M = 6** · smoke: [TZ016-OWNER-SMOKE.md](../workers/developer/notes/TZ016-OWNER-SMOKE.md)  
**Канон ops:** [docs/TOURNAMENT-BROADCAST.md](../docs/TOURNAMENT-BROADCAST.md)  
**Стыковка с кодом:** [docs/TOURNAMENT-BROADCAST-IMPL.md](../docs/TOURNAMENT-BROADCAST-IMPL.md)

Платформа не кодирует CS. OBS выбирает источник игры. Один ПК владельца остаётся полным стендом.

---

## 0. Цель (для людей)

В день турнира картинка CS снимается **не** на ПК с OBS: режиссёр в другом городе шлёт игру, dedicated на VPS можно снести на ночь, комментаторы смотрят превью без минуты Twitch.

Дома владелец по-прежнему поднимает **всё на одном ПК**: dedicated, захват CS, оверлей, пульт, по желанию `/watch`.

---

## 1. Scope

**В scope:**

- MediaMTX: второй path для картинки CS (`cs2/<matchId>`), SRT (RTMP запас). WHIP `stk/<matchId>` не ломать
- Compose боя: API на Timeweb MySQL, без контейнера mysql; MediaMTX включён
- Linux: подъём dedicated из снимка 1–3 команды; отказ без секретов; плагины в образе
- `/watch` live: звук CS, если OBS его отдал (mix-minus — в OBS). Fake без звука
- Документы OBS: два источника на сцене `ingame` (local захват / remote SRT), без нового имени сцены
- Verify Fake и локальные скрипты живы

**Вне scope:**

- Discord как источник CS
- Третий VPS, Restream.io, Kubernetes
- Автовыставление базы 5 с / минуты Twitch из панели (ADR-024 v1)
- Новые имена сцен OBS
- Форк оверлея / пульта под «удалённый режим»
- Ручной выбор MVP, новые карточки (TZ015)
- Сырой RCON из API

**Уже есть (переиспользовать):**

- Overlay WS, `/director`, Agent, Bridge, карточки/MVP
- WHIP/WHEP path `stk/<matchId>`, ≤2 WHEP
- `live-cs2-local.ps1`, `dev-remote.ps1`, `install-local-cs2-plugins.ps1`
- Timeweb MySQL как канон владельца
- ADR-024: минута только на соцсети

---

## 2. Frozen (не менять без TL)

- **F1:** Имена сцен OBS: `waiting` · `intro` · `teams` · `ingame` · `break` · `winner`. Переключение local/remote — **вкл/выкл источника**, не вторая сцена
- **F2:** Live-кастеры: path **`stk/<matchId>`**. Сырой CS туда не публиковать
- **F3:** `live-cs2-local.ps1` и Game Capture на одном ПК **остаются** рабочим входом
- **F4:** Fake `/watch?media=fake` — без аудио (protocol 1). Live WHEP **может** нести звук, если publisher отдал дорожку (P4)
- **F5:** `verify.ps1` Fake **без** обязательного SRT, dedicated VPS и OBS
- **F6:** Минута Stream Delay — только соцсети, не WHIP (ADR-024). База ~5 с — только режим `remote`, ползунок OBS, не API
- **F7:** Секреты SRT/streamid/webhook/MySQL только в `.env`. Не в git, не в `workers/`
- **F8:** Коммиты только @owner
- **F9:** ≤2 WHEP на матч
- **F10:** Боевой API не использует `MYSQL_HOST=mysql` (это сервис дев-compose)

---

## 3. UX / режимы

| Режим | Картинка CS в OBS | База задержки | Dedicated |
|-------|-------------------|---------------|-----------|
| `local` | Game Capture на этом ПК | 0–1 с | `live-cs2-local.ps1` |
| `remote` | Media Source с `cs2/<матч>` | ~5 с | VPS-B из снимка |

Кастеры всегда `/watch`, не Twitch. На WHIP — mix-minus (без их микрофонов).

---

## 4. Техника

| Слой | Пути |
|------|------|
| MediaMTX | `infra/mediamtx/mediamtx.yml` · compose порты SRT |
| Compose боя | `infra/platform/docker-compose.broadcast.yml` (новый) |
| CS2 Linux | `scripts/cs2-up.sh` · установщик плагинов Linux |
| `/watch` звук | `apps/overlay` whepClient · WEBRTC-CONTRACT protocol 2 |
| OBS | `apps/director-agent/templates/README.md` |
| Канон | `docs/TOURNAMENT-BROADCAST.md` · `-IMPL.md` |

```text
local:  CS2 окно ──Game Capture──► OBS ──WHIP stk/──► MediaMTX ──WHEP──► /watch
remote: spectator OBS ──SRT cs2/──► MediaMTX ──► OBS ──WHIP stk/──► /watch
```

---

## 5. Приёмка (@owner)

- [ ] Один ПК: `dev-remote` / `live-cs2-local` как раньше; overlay и пульт живы
- [ ] `verify.ps1` Fake OK
- [ ] WHIP `stk/` не сломан (кастеры видят программу, не сырой CS)
- [ ] SRT path `cs2/` принимает поток (хотя бы loopback / две машины)
- [ ] Compose боя без mysql-контейнера; API на Timeweb
- [ ] VPS-B: нет секретов → dedicated не стартует; из образа — 1–3 команды
- [ ] `/watch` live со звуком CS, если OBS отдал; Fake без звука
- [ ] Сцена всё ещё `ingame`; два источника, не два имени

---

## 6. Промпты

См. ранбук **M = 6**. P6 = GATE.

## 7. Риски

| Риск | Митигация |
|------|-----------|
| Сломать Fake GATE | SRT только конфиг; verify без живого SRT |
| Смешать path | WHIP только с ПК OBS после сведения |
| Auth SRT = WHIP JWT | Отдельный streamid/passphrase |
| База 5 с на local | В доке и шаблоне OBS: local 0–1 с |
| Linux SteamCMD в CI | CI: синтаксис скрипта / dry-run, не app_update 730 |
