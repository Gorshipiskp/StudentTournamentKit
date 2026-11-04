# Выездной эфир — техника, текущий код, переход, один ПК

> Волны **1–5** сделаны в TZ016 P1–P5. Волна 6: сдвиг оверлея на пульте (`overlay_delay_seconds`, 0–8 с).  
> Спутник [TOURNAMENT-BROADCAST.md](TOURNAMENT-BROADCAST.md) (операционная схема).  
> ТЗ: [tasks/016_REMOTE-BROADCAST.md](../tasks/016_REMOTE-BROADCAST.md) · ранбук M=6 · smoke: [TZ016-OWNER-SMOKE.md](../workers/developer/notes/TZ016-OWNER-SMOKE.md).

Секреты не в этот файл.

---

## 0. Главный принцип

Платформа **не знает**, откуда картинка CS. Она знает матч, оверлей, пульт, Bridge, WHIP-path `stk/<matchId>`.

Новая концепция меняет **источник видео в OBS** и **где крутится dedicated**. API, оверлей, режиссёрская панель, вайтлист, карточки, MVP — те же.

Два режима **одной** сцены OBS, не два продукта:

| Режим | Когда | Откуда игра в OBS |
|-------|--------|-------------------|
| **`local`** | репетиция, дыры, «всё на моём ПК» | Game Capture / захват окна CS2 на этой же машине |
| **`remote`** | день турнира | Media Source / SRT с MediaMTX (снял режиссёр в другом городе) |

Переключение: выключить один источник, включить другой. Overlay, Agent, два энкодера, Twitch delay — **одни и те же**.

---

## 1. Что уже есть и его не переписываем

| Кусок | Сейчас | В новой схеме |
|-------|--------|----------------|
| Overlay snapshot + WS | `GET/WS …/overlay` | Без изменений |
| Пульт `/director` | сцены, карточки, MVP, чек-лист Twitch | Без изменений |
| Agent | OBS WebSocket, имена сцен | Живёт **на ПК OBS** в обоих режимах |
| Bridge + ingest | `round_end`, `players[]`, mvp | VPS-B или локальный DS — один контракт [CONTRACT.md](../infra/game-server/CONTRACT.md) |
| WHIP/WHEP | path **`stk/<matchId>`**, bearer Platform, ≤2 зрителя | Тот же path. OBS по-прежнему **публикует программу** (не сырой CS) |
| MediaMTX в Compose | profile `whip`, порты 8889/8189/8554/9997 | Тот же контейнер; добавить ingest CS **другим path** |
| MySQL Timeweb | канон владельца; compose-mysql запас | Бой remote: API → Timeweb. Локально: как сейчас `dev-remote.ps1` / `-AllowLocalDb` |
| `live-cs2-local.ps1` | DS + Bridge + API + фронты на одном ПК | Остаётся каноном режима `local` |
| `dev-remote.ps1` | API+фронты+MediaMTX, БД в облаке | Остаётся каноном «платформа с ноутбука» |
| ADR-024 | минута на Twitch, не на кастеров | Не отменяем. База ~5 с — **поверх**, только в `remote` |

Не тащить картинку CS через Platform API и не плодить второй оверлей.

---

## 2. Что именно новое (тонкий слой)

```text
                    ┌─ local: Game Capture CS2
OBS сцена ingame ───┤
                    └─ remote: SRT/RTSP  cs2/<matchId>  ← НОВЫЙ path MediaMTX
                               (режиссёрский OBS → VPS-A)

Дальше как сейчас:
  + Browser Source overlay
  + (опц.) SRT камеры с ноутбука по LAN
  + шина задержки
  + NVENC1 → соцсети
  + NVENC2 → WHIP stk/<matchId>   ← СТАРЫЙ path, не трогать
```

Два path на одном MediaMTX:

| Path | Кто пишет | Кто читает | Auth сейчас |
|------|-----------|------------|-------------|
| `stk/<matchId>` | ПК OBS (WHIP программы) | `/watch` WHEP | Bearer Platform (канон TZ011) |
| `cs2/<matchId>` | ПК режиссёра (SRT) | ПК OBS (pull) | **Отдельный** секрет/streamid, не WHIP-JWT |

Не публиковать сырой CS в `stk/…`: кастеры должны видеть **сведённую** картинку (игра+оверлей), иначе пульт и MVP разъедутся с тем, что они комментируют.

SRT в `mediamtx.yml` включён (`srt: yes`), path `~^cs2/.+$` рядом с `stk/`. Это конфиг того же сервиса, не новый контейнер. Режим `local` этот path может не использовать.

---

## 3. Задержка: два режима, один ADR

ADR-024 / [BROADCAST-DELAY.md](BROADCAST-DELAY.md): Stream Delay **минуты** только на выход соцсетей. WHIP без этой минуты. **Не ломать.**

| | `local` (один ПК) | `remote` (город) |
|--|-------------------|------------------|
| Путь CS до холста | ~0–100 мс (захват) | SRT ~2–3 с |
| База на шине | **0–1 с** (не 5: не зачем) | **~5 с** (подушка SRT/Wi‑Fi) |
| Twitch / YT / VK | +90…120 с | база + 90…120 с |
| WHIP `/watch` | почти live | ≈ база ~5 с |

Платформе не нужно знать базу в v1: это ползунок OBS. Поле `configured_broadcast_delay_seconds` по-прежнему hint **минуты Twitch**, не базы.

Замороженный F6 «WHIP has no delay» читать так: нет **минутной** задержки площадки. База 5 с в `remote` — буфер сведения, не Stream Delay Twitch.

Звук на `/watch`: Fake (`?media=fake`) без аудио. Live WHEP играет звук CS, если OBS отдал дорожку (mix-minus без миков кастеров). Минута Twitch на WHIP не вешается (ADR-024).

---

## 4. Режим `local`: всё на одном ПК

Обязательное требование владельца. Нельзя сделать «только выезд».

На одной машине одновременно могут быть:

- dedicated CS2 (как сейчас `Z:\…` + `live-cs2-local.ps1`);
- клиент CS2 (играть / spectator на `127.0.0.1:27015`);
- OBS (захват + оверлей + Agent);
- API / overlay / dashboard (`dev-remote.ps1` или compose);
- MediaMTX profile `whip` — если нужны кастеры на `/watch`;
- Timeweb MySQL по сети (как сейчас) или `-AllowLocalDb`.

GPU будет тяжело (CS2 + NVENC). Это ок для репетиции, не для «красивого 1080p60 на три площадки». На локали допустимо: один энкодер, без базы 5 с, Fake-матч без DS.

```mermaid
flowchart TB
  subgraph pc["Один локальный ПК владельца"]
    DS["CS2 dedicated + Bridge"]
    GAME["Клиент CS2"]
    API["API + overlay + dashboard"]
    OBS["OBS: Game Capture + оверлей"]
    MTX["MediaMTX опционально"]
    AG["Director Agent"]
    DS --> GAME
    DS -->|"webhook"| API
    GAME --> OBS
    API --> OBS
    AG --> OBS
    OBS -->|"WHIP stk/"| MTX
  end
  DB[("Timeweb MySQL или local")]
  API --> DB
  MTX --> W["/watch на том же ПК / LAN"]
  OBS --> TW["Twitch опционально + Stream Delay"]
```

Камера комментаторов: если кастер — вы же, USB-мик в этот ПК. Ноутбук по Wi‑Fi — как в выездной схеме, SRT на `127.0.0.1` не нужен; на `192.168.x` OBS-ПК (он же этот ПК).

**Не** гонять local-CS2 через SRT на тот же MediaMTX «чтобы было как в бою»: лишний энкодер и хуже картинка. Репетировать **сведение и WHIP** — да; репетировать SRT города — отдельный прогон с двух машин, не обязательный каждый вечер.

Скрипты, которые остаются входом в `local`:

1. `.\scripts\dev-remote.ps1` — платформа без Docker-MySQL.  
2. `.\scripts\live-cs2-local.ps1` — DS + матч live.  
3. `docker compose … --profile whip up -d mediamtx` — если нужен `/watch`.  
4. OBS: источник **Game Capture** включён, **SRT CS** выключен.

---

## 5. Режим `remote`: что меняется только снаружи

```text
ПК режиссёра     VPS-B CS2        VPS-A              ПК OBS
spectator    →   dedicated    →   API+Bridge events  overlay
OBS SRT      ─────────────────→   MediaMTX cs2/  →   Media Source
браузер /director ────────────→   nginx
                                  MediaMTX stk/  ←── WHIP программы
```

Код API не ветвится по режиму. Меняется `.env` на VPS-A (`MYSQL_HOST=Timeweb`, `MEDIAMTX_PUBLIC_URL=https://…`, ICE hosts) и OBS (какой источник игры активен).

Compose боя — **оверлей-файл**, не ломать дев-compose с mysql:

```text
infra/platform/docker-compose.yml           # как сейчас: mysql + api + nginx + profiles
infra/platform/docker-compose.broadcast.yml # api без depends_on mysql, mediamtx без profile
```

Локальный `verify.ps1` / Fake GATE по-прежнему бьёт в первый файл. Боевой VPS-A — оба или только overlay. Не тащить managed MySQL в контейнер `api` через `MYSQL_HOST=mysql`.

---

## 6. OBS: одна коллекция сцен на оба режима

Шесть имён сцен **не менять** (Agent). На `ingame`:

| Источник | `local` | `remote` |
|----------|---------|----------|
| `CS2 local` Game Capture | вкл | выкл |
| `CS2 remote` Media Source | выкл | вкл |
| `STK Overlay` Browser Source | вкл | вкл |
| `Casters` SRT с ноутбука | по желанию | вкл в день эфира |

Глаз: не включить оба CS сразу (двойная картинка). Можно горячую клавишу / студию с двумя сценами `ingame-local` / `ingame-remote` — **нельзя**: Agent ждёт ровно `ingame`. Значит только mute/hide источника, не второе имя сцены.

URL оверлея:

- `local`: `http://127.0.0.1:5173/overlay/{id}` или nginx `:8080`;
- `remote`: `https://<VPS-A>/overlay/{id}`.

Один и тот же Agent `.env`: `STK_MATCH_ID`, пароль OBS. На `local` match id с `live-cs2-local`; на `remote` — с боевого API.

---

## 7. Волны перехода (чтобы local не падал)

Каждая волна зелёная, если `verify.ps1` и `live-cs2-local` (или Fake) живы. Не включать выезд «большим взрывом».

### Волна 0 — канон на бумаге

Сделано: [TOURNAMENT-BROADCAST.md](TOURNAMENT-BROADCAST.md) + этот файл + **TZ016** (ранбук P1…P6). Код — с P1.

### Волна 1 — MediaMTX умеет ingest CS, WHIP не сломан

**Сделано (TZ016 P1):** `srt: yes`, path `~^cs2/.+$`, порт 8890/UDP, passphrase из `.env` (не WHIP JWT). WHIP `stk/` не менялся. `verify.ps1` живой SRT не требует.

### Волна 2 — боевой compose overlay

**Сделано (TZ016 P2):** `docker-compose.broadcast.yml` — нет mysql, `MYSQL_HOST` с хоста, mediamtx без `--profile whip`. Дев-compose и `UPDATE.md` profile `whip` на месте. `verify.ps1` только `config`, без `up`.

### Волна 3 — VPS-B из снимка

**Сделано (TZ016 P3):** `cs2-up.sh` без секретов не стартует; `install-linux-cs2-plugins.sh` (dry-run в CI). `live-cs2-local.ps1` / Windows-установщик не трогали. CI не качает CS2.

### Волна 4 — OBS-практика (без кода STK)

**Сделано (TZ016 P5):** на `ingame` источники `CS2 local` / `CS2 remote`; глаз, не вторая сцена. Минута ≠ база. Мультистрим — док (Aitum), не плагин в репо.

### Волна 5 — звук кастерам на `/watch`

**Сделано (TZ016 P4):** WHEP recvonly audio; Fake без аудио; mix-minus — операционка OBS. `verify` Fake без регресса.

### Волна 6 — оверлей vs SRT

**Сделано:** общая задержка оверлея на пульте (счёт + карточки + MVP одним числом). URL `?delay=` перекрывает пульт. Не `live_fx` и не база 5 с.

Порядок волн **1 → 2 → 3** можно параллелить 4 (руками). Волна 5 — единственная, где трогаем продукт `/watch`.

---

## 8. Скрипты: кто для какого режима

| Скрипт | `local` | `remote` |
|--------|---------|----------|
| `dev-remote.ps1` | да (платформа на ПК) | нет (платформа на VPS-A) |
| `live-cs2-local.ps1` | да | нет |
| `dev-desk.ps1` | да, удобный пульт запусков | не обязан |
| `verify.ps1` | да, всегда | да, до выезда |
| compose `--profile whip` | да, кастеры на LAN | на VPS-A mediamtx всегда |
| `cs2-up.sh` | нет | да, VPS-B |
| `deploy-cs2.sh` / `install-linux-cs2-plugins.sh` | не для Windows DS | первый образ Linux |

Не склеивать `live-cs2-local.ps1` и `cs2-up.sh` в один файл: разные ОС и жизненный цикл (всегда на диске vs снимок).

---

## 9. Риски стыковки

| Риск | Почему | Как не наступить |
|------|--------|------------------|
| Сломать Fake GATE | MediaMTX не в verify | SRT только конфиг; тесты API без живого SRT |
| Смешать path | Кастеры видят сырой CS без оверлея | WHIP только с ПК OBS после сведения |
| Auth SRT = WHIP JWT | Режиссёрский ПК не ходит в `whip-publish` | Отдельный секрет streamid |
| База 5 с на local | Кастер комментирует «кашу» | В `local` база 0–1 с |
| Второе имя сцены `ingame` | Agent не переключит | Hide источника, не новая сцена |
| Compose api → `MYSQL_HOST=mysql` на VPS | Dual-write / пустая БД | Overlay compose без сервиса mysql |
| F4 audio off сломать Fake | CI и репетиции | Аудио только protocol 2 / `?media=whep` |

---

## 10. Решение «сейчас / потом»

**Сейчас, без кода:** крутить турнир уже можно руками — `local` как сегодня; `remote` костылём (SRT listener **на ПК OBS** с пробросом порта, минуя MediaMTX), пока волна 1 не закрыта. Overlay и пульт уже с Timeweb.

**Первый код, который имеет смысл:** волна 1 (SRT path рядом с `stk/`), потому что не ломает один ПК и закрывает главный дырявый кусок выезда.

**Не начинать с:** переписывания Agent под FFmpeg-задержку (ADR-024 v2), Kubernetes, третьего VPS, Discord как источник.

---

## 11. Короткий выбор в день работы

```text
Нужно потрогать продукт / карточки / Fake?
  → один ПК, local, Game Capture или вообще без CS2

Нужно проверить dedicated + Bridge?
  → live-cs2-local.ps1, всё ещё один ПК

Нужно проверить кастеров /watch?
  → тот же ПК + profile whip; база задержки 0

День турнира, режиссёр в другом городе?
  → remote: VPS-A/B, SRT cs2/, база ~5 с, WHIP stk/ как сейчас
```

Одной фразой: **STK остаётся мозгами эфира; OBS выбирает, откуда картинка CS; один ПК = Game Capture и старые скрипты; выезд = новый path MediaMTX и снимок dedicated, без форка продукта.**
