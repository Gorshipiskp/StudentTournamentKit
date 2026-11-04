# WORKLOG — developer

> Архив старше 3 дней → `worklog_archives/`

---

## 2026-08-26 — UX P5/5 ошибки и пустые экраны

- Сеть/500: «нет связи / сервер не ответил», не сырой английский
- Пустые: журнал, поиск настроек, судья если матч не загрузился; табло без «overlay»
- **UX 5/5 закрыт**

## 2026-08-26 — UX P4/5 админка турнира

- Команды / сетка / оформление: подсказка «что дальше» сверху; внизу кнопка следующего шага
- Steam и оформление без жаргона; MatchOps не трогал
- **стоп — P5 новый чат** (ошибки и пустые экраны)

## 2026-08-26 — UX P3/5 судья и комментатор

- Судья: что делать сейчас; пауза «игра стоит / запрошена»; без ?token в ошибках
- Комментатор: нет картинки / включите звук; без Agent и WHEP на экране
- **стоп — P4 новый чат** (админка турнира)

## 2026-08-26 — UX P2/5 пульт режиссёра

- Сверху: что сделать сейчас; строка «на эфире / в OBS пока»
- Без жаргона: не «агент/overlay», а программа OBS и табло; все кнопки сцен, карточек, MVP, сдвига на месте
- **стоп — P3 новый чат** (судья и комментатор)

## 2026-08-26 — UX P1/5 вход и запуск матча

- Старт дашборда: «Подготовить турнир» и «Открыть пульт матча»
- На сетке: шаги запуска (кого пускаем → репетиция/живой → ссылки → OBS → табло); кнопки на месте
- Меню: «Переменные» → «Настройки»; «Новый турнир» / «Команды»; «Номер матча» / «Открыть пульт»
- **стоп — P2 новый чат** (пульт режиссёра)

## 2026-08-26 — Аудит P10/10 сводка

- Fake: `verify.ps1` прошёл (OBS и живой CS2 не нужны)
- Лаборатория оверлея: секрет убирается из адреса; сбой выдачи эфира — «сервис недоступен», не текст ошибки
- **аудит закрыт**

## 2026-08-26 — Аудит P9/10 тесты / гонки / ошибки

- Раздача очереди событий: ошибка одного сообщения не стопорит эфир и не даёт 500 после уже сохранённой сцены
- Сокеты: отменённая половина ожидания дожидается конца, не висит в фоне
- Тесты: яд очереди, база недоступна, лимит WHEP с нескольких потоков
- **стоп — P10 новый чат** (сводка + minor; verify Fake)

## 2026-08-26 — Аудит P8/10 дашборд / судья /watch

- После входа по ссылке секрет убирается из адресной строки (пульт, судья, комментатор)
- Токен режиссёра в браузере только на этот матч; ссылки команды и токен OBS на экране не светятся
- Сокет судьи: поколение + закрытие старого; опрос не пишет в размонтированную страницу
- **стоп — P9 новый чат** (тесты / гонки / ошибки)

## 2026-08-26 — Аудит P7/10 инфра

- Nginx: путь `/api/v1/…` доходит до API целиком (раньше обрезался)
- MySQL, API и панель MediaMTX с хоста только на 127.0.0.1; оверлей для OBS — порт nginx
- Записи матчей (.dem) больше не в git (файлы на диске остаются)
- **стоп — P8 новый чат** (дашборд / судья /watch)

## 2026-08-26 — Аудит P6/10 админка / .env

- Файл настроек только `.env…` внутри каталога проекта; из админки нельзя сменить путь
- В списке переменных нет полного пути на диске; в диагностике пароль из URL вырезан
- «Показать секреты» и скачать .env — с подтверждением
- **стоп — P7 новый чат** (compose / nginx / скрипты)

## 2026-08-26 — Аудит P5/10 CS2 ingest / Bridge

- Webhook: подпись до ответа «матч не найден»; без секрета — отказ, не 500
- Два одинаковых события подряд: повтор, не падение базы
- На сервер уходят только SteamID64; мусор в списке не пускает
- Счётчик убийств за раунд и список команд на Bridge без гонки словаря
- **стоп — P6 новый чат** (админка / .env / диагностика)

## 2026-08-26 — Аудит P4/10 оверлей клиент

- Очередь сдвига: старая версия не перекрывает новую; сдвиг 0 сбрасывает ждущие кадры
- Сокет оверлея: поколение + закрытие старого при переподключении; уход со страницы не переподключается
- WHEP: таймер ICE и fetch рвутся при close; signaling не договаривается после ухода
- **стоп — P5 новый чат** (CS2 ingest / Bridge / вайтлист)

## 2026-08-26 — Аудит P3/10 агент OBS

- Ping каждые 20 с, иначе через минуту тишины агент рвал сокет
- Повтор того же desired не сбрасывает ожидание; отмена сцены до резки работает
- Обрыв OBS: статус «нет связи», запросы не зависают
- **стоп — P4 новый чат** (оверлей клиент)

## 2026-08-26 — Аудит P2/10 пульт

- Смена сцены / ручное табло / FX: организатор или приглашение режиссёра (`director.control`)
- Ссылки команды дают `/director/{матч}?token=`; OBS GET/WS оверлея без токена
- Лаборатория: «на живой матч» только со ссылкой режиссёра
- **стоп — P3 новый чат** (агент OBS / таймер сдвига)

## 2026-08-26 — Аудит P1/10 доступ API

- Логин / агент / HMAC / MediaMTX: сравнение через хеш, короткая подпись → отказ, не 500
- Организатор обязателен: создать матч, серверы, инвайты (кроме redeem), пауза/форfeit, foundation probe
- Не трогал пульт: PATCH production и overlay override/fx (P2)
- Скрипт live-cs2 и стол разработчика шлют Bearer; `.env` нельзя направить на произвольный файл
- **стоп — P2 новый чат** (копипаст `notes/TZ-AUDIT-NEW-CHAT.md`)

## 2026-08-16 — TZ017 P4 GATE

- OWNER-SMOKE ≤10 мин = §5 (lab → один ПК delay 0 → сдвиг если есть → без STK)
- verify.ps1 Fake; F7 без OBS и без файла заставки
- ТЗ **gate_ready**; **стоп** — ждёт @owner smoke → done

## 2026-08-16 — TZ017 P3 Выезд: сдвиг + заставка STK

- `desired.overlay_delay_seconds` = то же число, что snapshot оверлея (0–8)
- Агент ждёт delay×1000+280 мс; смена сдвига без сцены — не режет
- Шаблон OBS: STK Fade/Stinger локально, без файла — Fade; F2 браузер не гасить
- **стоп — P4 новый чат** (GATE + smoke)

## 2026-08-16 — TZ017 P2 Смешение local (агент/OBS)

- Резка не в тот же тик: ждать 280 мс (как закрытие шторки), F10 сбрасывает таймер
- Перед резкой: переход `STK`, иначе Fade ~280 мс, иначе стык; студия — превью + Trigger
- Fake: переходы пустые; часы в тестах без реального sleep
- **стоп — P3 новый чат** (сдвиг оверлея + файл заставки)

## 2026-08-16 — TZ017 P1 Шторка в лаборатории

- Смена сцены: закрыть 280 мс → смена вёрстки → открыть (характер маршрута)
- F9/F10: не трогать round_win на ingame; последнее scene, не очередь
- Lab кнопки сцен на русском; vitest фаз + overlay build
- **стоп — P2 новый чат** (агент/OBS)

## 2026-09-18 — TZ018 P0: рофл 18+ chaos

- docs/CHAOS-TOURNAMENT.md — видение; донаты, симметрия, комментаторы, game events
- ТЗ018: режиссёр «Запустить сейчас» вне очереди (F4–F5); ранбук M=5
- **стоп** — P1 код (director fire + broadcast overlay)

## 2026-08-16 — TZ017 P0: переходы сцен

- ТЗ: шторка оверлея + резка OBS под ней + опциональная заставка `STK`
- Ранбук M=4; копипаст P1 в `TZ017-NEW-CHAT.md`
- **стоп** — P1 новый чат (лаборатория, без OBS)

## 2026-08-15 — Дефьюз 5/10 с + отмена

- Таймер дефьюза: кит 5 с, без кита 10 с; C4 продолжает идти
- Слезли с бомбы → снова часы C4 (событие abort + запасной сброс)
- Bridge **0.3.11**; лаб: «Сорвали»
- **стоп** — @owner copy DLL 0.3.11

## 2026-08-15 — Реакции CS2 на оверлее

- Bridge 0.3.10: смерть + урон → пульс состава; `player_death` (эйс с 5)
- Оверлей: лента фраг/эйс не сбивает бомбу; карточки вспыхивают от урона
- Лаб: Урон / Фраг / В голову / Эйс
- **стоп** — @owner copy `STK.Bridge.dll` 0.3.10 на dedicated

## 2026-08-15 — Проверка скриптов

- `verify.ps1` GATE OK (167 pytest, overlay 42, judge 5, agent)
- Починен `verify.sh` (был TZ004); BridgeVersion 0.3.9 в live-cs2-local; README честно про bash twin
- **стоп** — живые `dev-remote`/`live-cs2-local` не поднимал (нужны БД/DS)

## 2026-08-15 — Админ: состояние стенда

- `/admin/status`: база, эфир, SRT, /watch с другого ПК, dedicated, активные матчи
- Каждая карточка: что, где, почему, что сделать; баннер на списке турниров
- **стоп** — смотреть в админке при живом API

## 2026-08-15 — Тесты карточек / покупки

- overlay: lab buy, короткие имена оружия, delay_ms; API heartbeat buy → overlay version
- Прогон: overlay 42, Bridge 22, API unit 44+ (полный *_unit), fake-cs2 7, judge 5, Go webrtc/application
- **стоп** — живой dedicated/API по-прежнему выкл.; DLL на DS не 0.3.9

## 2026-08-15 — Проверка сервера / матча / UI

- Dedicated не запущен (есть клиент Steam). API/nginx/Agent/фронты down. MySQL 3306 жив
- На DS DLL 14.08 (0.3.8), в репо 0.3.9 19:39. MediaMTX ок, публикаций нет
- **стоп** — поднять API+dedicated+фронты по команде @owner

## 2026-08-15 — Проверка эфира

- MediaMTX жив; контейнер был без SRT — пересоздан, `:8890/udp` слушает
- API/nginx/Agent не запущены; WHIP/WHEP path пустые (никто не публикует)
- **стоп** — поднять Platform API, если нужен /watch и оверлей

## 2026-08-15 — Карточки: края кадра

- Колонки слева/справа, центр свободен; без подписей гранат, короткое имя оружия
- Покупка −$ и ствол как раньше
- **стоп** — глянуть в лабе / OBS (@owner)

## 2026-08-15 — Карточки: live buy

- Bridge 0.3.9: ItemPickup/Purchase → heartbeat; в freeze 1 с; винтовка из инвентаря, не нож
- Оверлей: крупнее карточки; −$ и появление оружия; лаб «Купить AK-47»
- **стоп** — скопировать DLL 0.3.9 на DS (@owner)

## 2026-08-15 — Admin .env панель

- `/admin/env`: список из .env.example + файл; секреты скрыты; сохранить / скачать / импорт
- API organizer-only; значения не логируются; бэкап `.env.bak`
- **стоп** — ждёт @owner

## 2026-08-15 — STK.Bridge RCON match id

- Консоль/RCON: `stk_matchid` на ходу, sequence с нуля, запись в config.json
- Ещё: status, serverid, reload, heartbeat, allowlist add/open/clear/kick; не чат (`SERVER_ONLY`)
- **стоп** — скопировать DLL на DS (@owner)

## 2026-08-15 — TZ016 overlay delay

- Пульт «Задержка оверлея» 0–8 с: счёт, карточки, MVP одним сдвигом; `?delay=` в URL перекрывает
- Не база 5 с и не минута Twitch (F6)
- **стоп** — ждёт @owner smoke

## 2026-08-15 — TZ016 P6 Docs + GATE

- OWNER-SMOKE ≤10 мин (= §5 ТЗ); один ПК первым; ТЗ/индекс **gate_ready**
- verify артефакты P1–P5 + smoke; Fake без обязательного SRT/VPS/OBS
- **стоп** — ждёт @owner smoke → done

## 2026-08-15 — TZ016 P5 OBS ingame local/remote

- `templates/README`: `CS2 local` + `CS2 remote` на одной `ingame`; глаз, не `ingame-remote`
- Задержки: local 0–1 с, remote база ~5 с, минута только соцсети (F1 F6)
- **стоп — P6 новый чат** (OWNER-SMOKE + GATE)

## 2026-08-15 — TZ016 P4 Звук /watch

- WHEP recvonly audio; нет дорожки — видео без падения. Fake `?media=fake` без звука (F4)
- Mix-minus — в OBS на WHIP, без миков кастеров. Контракт + ADR-037 уточнены
- **стоп — P5 новый чат** (OBS local/remote на ingame)

## 2026-08-15 — TZ016 P3 Linux dedicated

- `cs2-up.sh` без PLATFORM_URL / CS2_WEBHOOK_SECRET / STK_SERVER_ID → exit 1, dedicated не стартует
- `install-linux-cs2-plugins.sh` + `deploy-cs2.sh` вызывает его; CI не качает CS2; Windows-скрипты не трогали
- **стоп — P4 новый чат** (звук /watch). Первый образ на VPS — @owner / devops

## 2026-08-15 — TZ016 P2 Compose боя

- `docker-compose.broadcast.yml`: api+nginx+mediamtx, без mysql; MediaMTX не за profile whip
- F10: `STK_BROADCAST=1` + `MYSQL_HOST=mysql` → API не стартует; verify только `config`
- **стоп — P3 новый чат** (cs2-up.sh)

## 2026-08-15 — TZ016 P1 MediaMTX path cs2/

- `srt: yes`, path `~^cs2/.+$` рядом с `stk/`; порт 8890/UDP; passphrase из `.env` (не WHIP JWT)
- WHIP `mediamtx_path` = `stk/`; unit credentials 6 passed; verify без живого SRT
- **стоп — P2 новый чат** (compose боя)

## 2026-08-15 — TZ016 P0 Ранбук выездного эфира

- ТЗ `016_REMOTE-BROADCAST.md`; ранбук M=6; NEW-CHAT P1
- Вертикали: MediaMTX cs2/ → compose боя → cs2-up → звук watch → OBS ingame → GATE
- **стоп — P1 новый чат**

## 2026-08-15 — Выездной эфир: техника и один ПК

- `docs/TOURNAMENT-BROADCAST-IMPL.md`: local vs remote, волны 0–6, path `cs2/` рядом с `stk/`
- Локальный ПК не ломаем: `live-cs2-local` / `dev-remote` остаются входом

## 2026-08-15 — Выездной эфир от А до Я

- Канон: `docs/TOURNAMENT-BROADCAST.md` — 2 VPS, Timeweb MySQL, база ~5 с, WHIP vs соцсети, снимок CS2
- Ссылки из PRODUCTION-RUNBOOK / BROADCAST-DELAY / PROJECT; коммиты @owner

## 2026-08-14 — TZ015 P5 Docs + GATE

- OWNER-SMOKE ≤10 мин (= §5 ТЗ); ТЗ/индекс **gate_ready**; verify artifacts TZ015 + 0018
- verify.ps1 Fake **VERIFY OK** (151 pytest + Fake 7 + overlay 26); round_end Fake несёт mvp
- **стоп** — ждёт @owner smoke → done

## 2026-08-14 — TZ015 P4 Авто-MVP с победой раунда

- `round_end.mvp` опционально; Fake после LoadMatch отдаёт MVP; Bridge 0.3.7 EventRoundMvp → тот же `round_end`
- Overlay: MVP в том же `round_win` (F3); режиссёр Авто-MVP вкл/выкл и «Скрыть MVP»; lab «Показать MVP»
- unit live_fx/overlay/Fake + overlay test+build + dashboard build + Bridge Release; **стоп — P5 новый чат**

## 2026-08-14 — TZ015 P3 Режиссёр включает полоску

- Override `player_cards_mode`: скрыть / авто / всегда (F4 скрыть сильнее; F5 авто только buy/freeze)
- Панель режиссёра и lab: **Карточки игроков** — те же три кнопки
- Bridge: вне заморозки фаза `live` (авто прячет полоску в раунде)
- overlay+dashboard build OK; unit mode/visible; **стоп — P4 новый чат**

## 2026-08-14 — TZ015 P2 Состав с сервера

- Bridge 0.3.5: GetSnapshot/heartbeat/round_* заполняют `players[]` с pawn (деньги, nades, HP, Steam, сторона)
- Platform: сшивка SteamID → ник и фото; нет в составе — ник с сервера + заглушка (F7: пустой список не рисует нули)
- Alembic 0018 `live_players_json`; overlay unit 5; Bridge tests 9; Fake pytest 5
- **стоп — P3 новый чат** (тумблеры режиссёра)

## 2026-08-14 — TZ015 P1 Полоска карточек (lab/Fake)

- Overlay: опциональный `player_cards`; полоска внизу `ingame`; пустой состав не рисует пятёрку нулей
- Lab: «Показать карточки» / «Убрать карточки»; старый snapshot без поля не падает
- CONTRACT черновик `players[]`; Fake после LoadMatch — 10 мок-игроков
- overlay test+build OK; Fake pytest 5 passed; **стоп — P2 новый чат** (Bridge pawn)

## 2026-08-14 — TZ014 P5 Docs + GATE

- OWNER-SMOKE ≤10 мин (= §5 ТЗ); ТЗ/индекс **gate_ready**; verify artifacts 0016+0017
- verify.ps1 Fake **VERIFY OK** (136 pytest + Fake 4 + frontends); сырого RCON в API нет
- **стоп** — ждёт @owner smoke → done

## 2026-08-14 — TZ014 P4 Честные статусы

- Строка у блока: ещё не отправляли / отправлено / на сервере N / сервер не отвечает (без логов Bridge)
- Красным: «нет Steam — не пустим»; пустой список — баннер + confirm перед live (F3)
- unit 16 related; dashboard build OK; **стоп — P5 новый чат**

## 2026-08-14 — TZ014 P3 Старт live и спек

- Сбор SteamID: состав без пустых + extras на матче (JSON, F4 — не сносится сеткой)
- start-live сам шлёт `SetPlayerAllowlist`, затем LoadMatch; игрок без Steam не в payload
- MatchOps: «Добавить спека / админа» (парсер TZ013) + **Обновить на сервере**
- unit 14 related passed; dashboard build OK; **стоп — P4 новый чат**

## 2026-08-14 — TZ014 P2 Bridge кикает чужих

- Один кикер: Bridge. `SetPlayerAllowlist` кладёт набор; `LoadMatch` его **не** сбрасывает
- Пустой применённый список = никого не пускать (F3). До первой команды — не кикаем (локальный DS)
- Connect / повтор apply: кик `kickid` на сервере, текст «нет в составе матча» (не RCON из API)
- Мок-connect: 5 unit; plugin Release build OK; Fake pytest 4 passed; **стоп — P3 новый чат**

## 2026-08-14 — TZ014 P1 Контракт + список в админке

- **Механизм (один):** кик в Bridge на connect. Roster MatchZy не второй кикер (LoadMatch ещё stub; JSON состава — статы, не калитка входа)
- CONTRACT: `SetPlayerAllowlist` `{ steam_ids }`; Fake ack + `allowlist` в snapshot; пустой список валиден
- MatchOps блок **«Кто может зайти»**: пустят / нет ID; GET `/join-list`; слово whitelist в UI нет
- Fake pytest 4 passed; join-list unit 3; dashboard build OK; **стоп — P2 новый чат**

## 2026-08-14 — TZ013 P5 Docs + GATE

- OWNER-SMOKE ≤10 мин (= §5 ТЗ); `.env.example` ключ Steam пустой; ТЗ **gate_ready**
- verify.ps1 Fake **VERIFY OK** (126 pytest + frontends); починен overlay-тест 429 («двое», не цифра 2)
- **стоп** — ждёт @owner smoke → done

## 2026-08-14 — TZ013 P4 Статусы и URL для эфира

- Заглушка с буквой ника (GET SVG); подписи «своё фото» / «из Steam» / «нет Steam»
- `avatar_url` всегда с Platform + `steam_id`; битая картинка → буква, список не падает
- unit 35 related passed; dashboard build OK; **стоп — P5 новый чат**

## 2026-08-14 — TZ013 P3 Аватар Steam

- Кэш URL GetPlayerSummaries; своё фото не затирается; без ключа / Steam лёг — сохранение ID и своё фото работают
- Кнопка «Подтянуть из Steam»; `avatar_url` всегда с Platform; vanity `/id/…` резолвится, если ключ есть
- unit мок HTTP 31 related passed; dashboard build OK; **стоп — P4 новый чат**

## 2026-08-14 — TZ013 P2 Своё фото

- alembic 0014: `avatar_blob` + `avatar_content_type`; POST/DELETE/GET `/api/v1/players/{id}/avatar`
- Лимит 2 МБ, jpeg/png/webp; без фото GET = 404; «Команды»: превью 56px, Загрузить / Убрать
- unit avatar 4 passed; dashboard build OK; **стоп — P3 новый чат**

## 2026-08-14 — TZ013 P1 SteamID в составе

- Парсер ID64 + `/profiles/7656…`; vanity `/id/…` — просит ID64 (без Steam API)
- create/PATCH: нормализация; один SteamID на турнир (409); пустой = черновик
- «Команды»: поле Steam, статусы «привязан» / «нет»; unit 18 passed; dashboard build OK
- **стоп — P2 новый чат**

## 2026-08-14 — Ранбуки TZ013–015 (вертикали)

- Переписаны по prompt-runbook: 1 P = срез UI+данные; последний P = GATE
- M=5 у всех трёх; NEW-CHAT = копипаст P1
- **стоп** — исполнение с TZ013 P1

## 2026-08-14 — ТЗ 013–015 (состав / вайтлист / HUD)

- [013 SteamID+аватар](../../tasks/013_PLAYER-IDENTITY.md) · [014 вайтлист](../../tasks/014_SERVER-ALLOWLIST.md) · [015 карточки+MVP](../../tasks/015_PLAYER-HUD.md)
- Ранбуки + NEW-CHAT в notes; очередь: сначала 013
- **стоп** — исполнение с нового чата P1 TZ013

## 2026-08-14 — TZ012 P5 Docs + GATE

- README desk + scripts/README; TZ012-OWNER-SMOKE ≤10 мин (= §5 ТЗ)
- ТЗ/индекс → **gate_ready**; verify.ps1 не затронут
- **стоп** — ждёт @owner smoke → done

## 2026-08-14 — TZ012 P4 Polish

- Пульс статусов; «Поднять базовый стек»; copy URL + toast; `?match=` + sync query
- Две колонки ≥1100px; микро-анимации карточек/live-dot
- **стоп — P5 новый чат**

## 2026-08-14 — TZ012 P3 Match block

- MatchPanel: ID + localStorage, create/verify через Desk→Platform proxy
- Ссылки overlay/director/lab/judge; «Открыть всё»; Live CS2 окно
- **стоп — P4 новый чат**

## 2026-08-14 — TZ012 P2 Desk UI

- Vite+Svelte :5199, ui-tokens; карточки Start/Stop/Open; proxy → :7199
- `scripts/dev-desk.ps1`; build OK; **стоп — P3 новый чат**

## 2026-08-14 — TZ012 P1 Desk API

- `apps/dev-desk` FastAPI 127.0.0.1:7199; registry PID; start/stop api/vite/mediamtx
- `scripts/dev-desk-api.ps1`; smoke judge start→port→stop; unit 4 passed
- **стоп — P2 новый чат**

## 2026-08-14 — TZ012 P0 Dev Desk plan

- ТЗ [012_DEV-DESK](../../tasks/012_DEV-DESK.md) + ранбук M=5 + NEW-CHAT
- Панель: блок без match ID + блок матча; стиль ui-tokens; оркестрация скриптов

## 2026-08-13 — Overlay lab panel

- `/overlay-lab`: ручной вызов FX/сцен/счёта; опционально push на матч
- API `POST /matches/{id}/overlay/fx`

## 2026-08-13 — Round win FX visible

- round_start больше не затирает FX победы; round_win крупнее (~6.5с)
- EventFx: TTL от момента получения в браузере

## 2026-08-13 — Sequence rewind after Bridge restart

- Platform: rewind ≥10 → apply (не дропать round_end); snapshot может понизить last_sequence
- Bridge 0.3.3: sequence.txt persist; live match repaired from snapshot

## 2026-08-13 — Bridge 0.3.2 round_end always

- Не глотать round_end на warmup/ошибке GameRules — иначе нет счёта и FX
- install-local-cs2-plugins: DLL поставлен на DS

## 2026-08-13 — Bridge round from game (0.3.1)

- Warmup → round 0; no round_* webhooks in warmup; GetSnapshot refreshes from CCSGameRules
- Platform: round_start+warmup не переводит в live; reconcile warmup → round 0

## 2026-08-13 — Organizer score sync

- Кнопка «С сервера»: GetSnapshot с CS2 → матч + overlay (сброс ручных overrides счёта)
- Ручная запись — отдельно; POST `/score-sync` `from_server=true` по умолчанию
- Тест: stale 0:1 r6 → warmup 0:0

## 2026-08-13 — Branding logo cache bust

- logo/bg URL `?v=<hash>`; admin preview uses version; ETag on asset GET

## 2026-08-12 — dev-remote MediaMTX

- `dev-remote.ps1` поднимает `mediamtx` (`--profile whip`); `-SkipMediamtx` чтобы пропустить
- README scripts обновлён

## 2026-08-12 — Admin UI simplify

- Action-first admin: no guide block; delay under «Дополнительно»
- Stepper mobile-only; shorter shell/rail; MatchOps compact links
- docs/alpha/organizer + dashboard README; build OK

## 2026-08-12 — Director UI simplify

- Scenes-first console; problems-only health; more folded (score/delay/audit)
- Removed dock / filters / duplicate summary; build OK

## 2026-08-12 — Overlay CS2 live FX

- Bridge 0.3.0: bomb_planted / defuse_start / defused / exploded + round winner
- API `data.fx` via live_fx; EventFx UI (timer, plant, defuse, explode, round win)
- CONTRACT + OVERLAY-CONTRACT; tests green; Bridge builds

## 2026-08-12 — BMM tokens on all frontends

- `packages/ui-tokens` (Sora · bone/amber · near-black) + Vite alias `@stk/ui-tokens`
- dashboard / judge / overlay(+watch) restyled; OBS canvas transparent
- builds + judge/overlay tests green

## 2026-08-12 — Overlay restyle P4/4 (wave closed)

- ScoreFlash on ingame/break/winner + watch; debug chip only `?debug=1`
- OWNER-SMOKE note; director.md visual checks; README P1–P4 closed
- build + vitest OK

## 2026-08-12 — Overlay restyle P3/4

- BrandMark on full-screen scenes; brand wash/logo badge; denser ingame HUD (A/B rails)
- aria-live score; reduced-motion; watch inherits brand colors
- build + vitest OK

## 2026-08-12 — Overlay restyle P2/4

- `/watch` cinema: scoreboard A/B accents, wait card, M/F hotkeys, tech tag
- App boot/deny under campus tokens; overlay no longer remounts on every version tick
- Intro/winner delayed enter; build + vitest OK

## 2026-08-12 — Overlay scenes restyle P1/4

- Campus broadcast: Manrope + Barlow Condensed, teal/campus gold, shared `.ov-panel`
- All 6 OBS scenes + OverlayView chrome; canvas stays transparent
- Waiting copy «Игра»; watch fonts aligned; build + vitest OK

## 2026-08-12 — Director UI/UX redesign

- Light broadcast console: RU scene buttons, health grid, scoreboard header
- Override → «Правка табло»; delay/checklist fold; toasts; agent offline callout

## 2026-08-12 — Commentator /watch UI redesign

- Cinema watch UI: scoreboard, scene, live pill, unmute/fullscreen, auto-hide chrome
- Human waiting/errors (no WHIP jargon); overlay OBS transparency unchanged

## 2026-08-12 — Judge UI/UX redesign

- Light mobile field panel: scoreboard, sticky dock actions, forfeit confirm
- Human errors/hints; live WS badge; boot/deny polish
- Labels synced in docs/alpha/judge.md + README

## 2026-08-12 — Admin UI iteration 2

- Shell: rail step nav, loading dim, sticky footer CTA
- List: search, collapsible guide, next-action hints
- Teams/Bracket sticky bars; regenerate confirm; MatchOps auto-links after start

## 2026-08-12 — Admin UI/UX redesign

- Light ops shell: AdminShell, AdminStepper, Toast, ConfirmDialog
- Pages: login/list, teams (progress + inline rename), bracket columns, MatchOps labels, branding preview
- Routes `/admin*` unchanged; director dark theme preserved via scoped `.admin-app`

## 2026-08-12 — TZ010 P6 GATE

- `verify.ps1` баннер TZ010 + артефакты hub/recovery/update/smoke/recon → **VERIFY OK**
- OWNER-SMOKE finalized **gate_ready**; tasks/010 gate_ready
- @owner → `production_ready=done`; коммиты @owner; TL: Twitch / BestTvGU

## 2026-08-12 — TZ010 P5 Second tournament + smoke draft

- [TZ010-OWNER-SMOKE.md](notes/TZ010-OWNER-SMOKE.md): draft ≤45 мин (hub nav + 2nd Fake + recovery drill)
- Hub: чеклист второго турнира + health one-liner; artifact list для verify P6
- Дальше P6 verify banner + GATE; **стоп**; коммиты @owner

## 2026-08-12 — TZ010 P4 Update path

- [docs/UPDATE.md](../../docs/UPDATE.md): git pull → migrate → profiles → /ready; F2 `.env`
- Pointers: hub, scripts/README, infra/platform, mediamtx; ROADMAP
- Compose `--profile whip --profile webrtc config` OK; `.env.example` без schema-дыр
- Дальше P5 second tournament + OWNER-SMOKE draft; **стоп**; коммиты @owner

## 2026-08-12 — TZ010 P3 Recovery

- [docs/PRODUCTION-RECOVERY.md](../../docs/PRODUCTION-RECOVERY.md): симптом→действие (Platform/Agent/OBS/Bridge/overlay/WHIP)
- Failure B: **done** (Go reconciler + pointer); не defer; pytest `test_failures_a_e` 5 passed
- Hub/ARCHITECTURE/INVARIANTS/director pointers
- Дальше P4 update path; **стоп**; коммиты @owner

## 2026-08-12 — TZ010 P2 Production hub

- [docs/PRODUCTION-RUNBOOK.md](../../docs/PRODUCTION-RUNBOOK.md): день матча Fake + второй турнир + оглавление
- Pointers: ALPHA-RUNBOOK, ALPHA-LIVE, alpha/{organizer,director,judge}, ROADMAP этап 7
- G2: live_whip в сводке Alpha; F3/F4 OK
- Дальше P3 recovery; **стоп**; коммиты @owner

## 2026-08-12 — TZ010 P1 RECON

- [TZ010-RECON.md](notes/TZ010-RECON.md): нет PRODUCTION-RUNBOOK hub; alpha docs разрознены
- Failure B: **уже покрыт** `reconciler_test.go` — P3 только человеческий recovery, без Agent redesign
- Дальше P2 hub; **стоп**; коммиты @owner

## 2026-08-12 — TZ010 runbook (Production Ready)

- ТЗ [tasks/010_PRODUCTION-READY.md](../../tasks/010_PRODUCTION-READY.md) + ранбук M=6 + NEW-CHAT
- Фокус: hub runbook, recovery, git pull update, второй турнир за часы; Fake CI
- СТОП кода — открыть Developer с [TZ010-NEW-CHAT.md](notes/TZ010-NEW-CHAT.md) P1/6 (после TL/owner приоритета)

## 2026-08-12 — TZ011 P6 GATE gate_ready

- `verify.ps1` баннер TZ011 + profile whip; VERIFY OK (119 pytest; MediaMTX не обязателен)
- OWNER-SMOKE финал; tasks/011 = gate_ready; ALPHA-LIVE live_whip ready/gate_ready
- `live_whip=done` только после @owner; СТОП коммиты @owner; TL Twitch/TZ010

## 2026-08-12 — TZ011 P5 docs/scripts deprecate FFmpeg live

- ALPHA-LIVE: трек `live_whip=ready`; `live_webrtc` deprecated
- director.md / Agent §4d / templates / webrtc README — канон WHIP
- `live-cs2-local` / `dev-remote`: нет `--live-webrtc`; печать WHIP; real OBS = scenes only
- `TZ011-OWNER-SMOKE.md` draft; health `components.whip` (informational)
- **Стоп — P6 новый чат** (verify + owner GATE); коммиты @owner

## 2026-08-12 — TZ011 P4 /watch WHEP

- `whepClient.ts` + `fetchWhepPlay`; default `media=whep`; Fake=`?media=fake`; mock=`?mock=1`
- UX: «Режиссёр ещё не начал эфир (WHIP)» + retry; overlay WS без изменений
- vitest watchAuth/whep helpers 9 OK
- **Стоп — P5 новый чат** (docs/scripts deprecate live-ffmpeg); коммиты @owner

## 2026-08-12 — TZ011 P3 whip/whep credentials API

- `POST …/whip-publish` (organizer), `POST …/whep-play` (commentator.watch), `POST …/internal/mediamtx-auth`
- Path `stk/<matchId>`; HMAC bearer (`MEDIAMTX_AUTH_SECRET`); WHEP cap ≤2 → 429
- Tests: `test_mediamtx_credentials_unit` + `test_whip_credentials_integration` (8 passed)
- **Стоп — P4 новый чат** (`/watch` WHEP); коммиты @owner

## 2026-08-12 — TZ011 P2 CONTRACT + ADR-037

- ADR-037 accepted in DECISIONS; ADR-022 superseded **for live**; ADR-008 уточнён
- WEBRTC-CONTRACT: protocol **1** Fake / **2** WHIP→MediaMTX→WHEP; credentials shape `whip-publish` / `whep-play` (F7/F9)
- TECH-STACK §4.1 + ARCHITECTURE §13 — минимальный diff
- **Стоп — P3 новый чат** (API handlers); коммиты @owner

## 2026-08-12 — TZ011 P1 spike MediaMTX / WHIP-WHEP

- Compose profile `whip` + `infra/mediamtx/` (v1.12.2); `.env.example` MEDIAMTX_*
- Lab: testsrc RTSP → path `stk/m_spike` → WHEP page **видео OK** (`ice: connected`)
- [TZ011-SPIKE.md](notes/TZ011-SPIKE.md): URL, ICE, WHIP∥Twitch = не один Service (dual-output)
- [ADR-037-DRAFT.md](notes/ADR-037-DRAFT.md) supersede ADR-022 for live
- OBS WHIP publish — @owner; **стоп — P2 новый чат**; коммиты @owner

## 2026-08-12 — TZ011 runbook (OBS WHIP)

- ТЗ [tasks/011_OBS-WHIP.md](../../tasks/011_OBS-WHIP.md) + ранбук M=6 + NEW-CHAT
- Номер **011**: TZ010 оставлен под Production Ready (индекс tasks)
- Канон: MediaMTX на Platform; Fake P2P для CI; FFmpeg/VC → legacy
- СТОП кода — открыть Developer с [TZ011-NEW-CHAT.md](notes/TZ011-NEW-CHAT.md) P1/6

## 2026-08-12 — live-cs2-local real-mode audit

- `live-cs2-local.ps1`: требует CS2_WEBHOOK_SECRET / CS2_INSTALL_DIR / organizer pass из `.env` (без тихого placeholder)
- В `.env` добавлены CS2_INSTALL_DIR + порты; прогон: матч `m_live_cs2` + `srv_local` live; Bridge `stk-bridge`; heartbeat в DB
- Fake не используется; 404 match_id больше не актуален после скрипта
- СТОП — @owner: connect + раунд; коммиты @owner

## 2026-08-12 — live-cs2-local.ps1 (owner UX)

- `scripts/live-cs2-local.ps1`: один запуск — .env, API, матч, assign, start-live, Bridge config, optional DS
- README / LOCAL-CS2 / OWNER-SMOKE / ALPHA-LIVE → скрипт как primary path
- СТОП — коммиты @owner

## 2026-08-12 — TZ009 P6 GATE gate_ready

- `TZ009-OWNER-SMOKE.md` — исполнимый чеклист + curl/PowerShell
- tasks/009 = **gate_ready**; ALPHA-LIVE / ROADMAP: ждут @owner для `live_cs2_local=done` (F5)
- Причина отсрочки: CS2 DS не отвечал на `:27099` в сессии (API `:8000` ok; Bridge DLL на Z:\ есть)
- VERIFY OK с P5; VPS/Twitch не в GATE
- СТОП — @owner: TZ009-OWNER-SMOKE; коммиты @owner; TL: Twitch или TZ010

## 2026-08-12 — TZ009 P5 verify Fake

- `verify.ps1` баннер/артефакты TZ009 (OWNER-SMOKE, RECON, start_match, Bridge GameScoreReader); **без** CS2 DS
- `.\scripts\verify.ps1` → **VERIFY OK — TZ009** (pytest 77+skip, fake-cs2, FE builds, go test)
- scripts/README note TZ009
- СТОП — P6 OWNER-SMOKE + GATE в новом чате; коммиты @owner

## 2026-08-12 — TZ009 P4 docs + smoke draft

- `TZ009-OWNER-SMOKE.md` (≤30 мин): DS → Bridge → start-live → счёт
- LOCAL-CS2-DS § Live-матч; ALPHA-LIVE-TRACKS §1 → TZ009 smoke; organizer: Fake vs локальный сервер
- СТОП — P5 verify (Fake, без обязательного DS) в новом чате; коммиты @owner

## 2026-08-12 — TZ009 P3 live start path

- `start_match_live` + `POST /api/v1/matches/{id}/start-live` (нужен assign + endpoint + secret; не srv_fake)
- Best-effort `LoadMatch` на Bridge; ответ с `bridge_config` (MatchId/ServerId без секрета)
- Dashboard: кнопка «Старт на локальном сервере»; Fake start без регрессии
- README game-server § Live локальный DS; unit `test_match_ops_unit` 7 passed
- СТОП — P4 docs/OWNER-SMOKE draft в новом чате; коммиты @owner

## 2026-08-12 — TZ009 P2 Bridge events

- CSS `RegisterEventHandler` → `round_start` / `round_end` (CONTRACT); CT→team_a, T→team_b via `CTeam.Score`
- `WebhookClient`: warn при non-2xx / transport (без секрета); snapshot из `MatchLiveState`
- `dotnet build` Release OK (net8 + API 1.0.340); DLL → LOCAL-CS2 plugins/STK.Bridge (0.2.0)
- Live DS **не** был запущен (`:27099` timeout); API `:8000` OK — owner: рестарт dedicated + round smoke
- СТОП — P3 live path в новом чате; коммиты @owner

## 2026-08-12 — TZ009 P1 recon

- `TZ009-RECON.md`: карта пробелов Fake vs DS; GATE = `heartbeat` + `round_end` (или score+раунд); целевой P2 + `round_start`
- Хуки P2: CSS game events (primary) · MatchZy HTTP log → Bridge adapter (alt); ссылки без выдуманных API
- LOCAL-CS2-DS чеклист готовности (gameinfo, plugins, 27015/27099, config/secret)
- Bridge README → TZ009-RECON; runbook P1=done
- СТОП — P2 в новом чате (не реализовывать хуки здесь)

## 2026-08-12 — TZ009 runbook (Live CS2 Local)

- tasks/009_LIVE-CS2-LOCAL.md + PROMPT-RUNBOOK M=6 + NEW-CHAT
- Production Ready сдвинут на **TZ010**
- СТОП — ждать новый чат P1/6 (TZ009-NEW-CHAT)
## 2026-08-12 — live blockers → ready

- `live_obs` = done (с TZ008); `live_cs2_local` / `live_twitch` = **ready**
- ALPHA-LIVE-TRACKS: раздел «Пробный матч — что делать тебе»
- СТОП — прохождение треков @owner; коммиты @owner
## 2026-08-12 — TZ008 GATE closed

- @owner: real OBS + live WebRTC / `/watch` OK → `live_webrtc=done`
- Encode bump: 1080p, 3500k, deadline=good, cpu-used=4 (пересобери Agent)
- TZ004 optional closed; ROADMAP People live done; next **TZ009**
- СТОП — коммиты @owner; TL: открыть TZ009
## 2026-08-12 — TZ008 P5 GATE gate_ready

- `TZ008-OWNER-SMOKE.md` (≤25 мин Virtual Cam → `/watch`)
- VERIFY OK TZ008; VCam 1-frame OK; Agent `--live-webrtc` path готов
- Full `live_webrtc=done` после @owner `/watch` (Docker Desktop down в сессии P5)
- Не production (TZ009); коммиты только @owner
- СТОП — owner: TZ008-OWNER-SMOKE

## 2026-08-12 — TZ008 P4 tests + verify

- Unit: FakeTrackRunBrief + live_track args/ffmpeg errors (без OBS)
- `verify.ps1` → **VERIFY OK — TZ008** (Fake CI; OBS не требуется)
- scripts/README: TZ008 note
- СТОП — P5 OWNER-SMOKE + GATE в новом чате

## 2026-08-12 — TZ008 P3 docs + operator

- Agent README §4c Live Virtual Cam (шаги); `docs/alpha/director.md` блок RU
- `ALPHA-LIVE-TRACKS` § live_webrtc = TZ008 steps; templates §3 + cross-links
- `live_webrtc` ещё **blocked** до P5 owner smoke
- СТОП — P4 tests + verify в новом чате

## 2026-08-12 — TZ008 P2 live publisher

- `live_track.go`: FFmpeg dshow → VP8 IVF → `TrackLocalStaticSample`; clear errors if ffmpeg/cam missing
- Flags: `--live-webrtc`, `--webrtc-device`, `--webrtc-ffmpeg` (mutex with `--fake-webrtc`)
- go test ./... OK; smoke: live publisher starts with Virtual Cam
- СТОП — P3 docs/operator guides в новом чате

## 2026-08-12 — TZ008 P1 contract + spike

- `WEBRTC-CONTRACT` § Live source (Fake CI / Live Virtual Cam; F1–F6)
- Spike Windows: device **OBS Virtual Camera**; 1-frame FFmpeg OK (1920x1080)
- `webrtc/README`: list_devices + IVF pipe + `-rtbufsize`; flags draft
- Agent README § 4c flags table; capture code = P2
- СТОП — P2 Agent live publisher в новом чате

## 2026-08-12 — TZ008 opened (Live WebRTC)

- ТЗ `tasks/008_LIVE-WEBRTC.md` + runbook M=5 + NEW-CHAT P1
- Sync: ROADMAP (TZ009=Production Ready), ALPHA-LIVE-TRACKS, tasks/README, WEBRTC-CONTRACT § Live, CURRENT S009
- СТОП — код только с P1 в новом чате (`TZ008-NEW-CHAT.md`)

## 2026-08-12 — TZ007 P6 GATE gate_ready

- `TZ007-OWNER-SMOKE.md` (≤40 мин Fake + чеклист приёмки)
- `verify.ps1` → **VERIFY OK — TZ007**; `alpha-dry-run.ps1` OK
- tasks/007 status=gate_ready; ROADMAP этап 6; live_*=blocked; CODE_CHANGE_BOARD
- Full GATE close после @owner smoke + post-mortem; не production (TZ009)
- СТОП — коммиты только @owner; owner: TZ007-OWNER-SMOKE

## 2026-08-12 — TZ007 P5 live tracks + post-mortem

- `docs/ALPHA-LIVE-TRACKS.md`: live_cs2_local / live_obs / live_twitch / live_webrtc = **blocked** + шаги и ссылки
- `docs/alpha/POST-MORTEM-TEMPLATE.md`; ссылки из ALPHA-RUNBOOK
- Live не требуется для Primary GATE
- СТОП — P6 verify + OWNER-SMOKE + GATE в новом чате

## 2026-08-12 — TZ007 P4 dry-run gaps

- Прогон `alpha-dry-run.ps1`: **ALPHA DRY-RUN OK** (verify 75 pytest); E2E блокеров нет
- Soft: API down на probe = ожидаемо; баннер verify ещё TZ006 → P6
- Fix: precheck `docs/alpha/*.md`; human steps → памятки; README § итог P4
- СТОП — P5 live tracks + post-mortem template в новом чате

## 2026-08-12 — TZ007 P3 operator guides

- `docs/alpha/organizer.md` · `director.md` · `judge.md` (RU, день Alpha, ≤2 стр.)
- Ссылки из ALPHA-RUNBOOK; cross-links dashboard / templates / judge / BROADCAST-*
- СТОП — P4 dry-run gap fixes в новом чате

## 2026-08-12 — TZ007 P2 alpha-dry-run

- `scripts/alpha-dry-run.ps1`: .env + Alpha artifacts + optional `-Migrate` + subprocess `verify.ps1` + human Fake E2E checklist
- `scripts/README.md` § alpha-dry-run; ссылка из ALPHA-RUNBOOK
- Прогон: **ALPHA DRY-RUN OK** (verify 75 pytest + frontends); API probe OK
- СТОП — P3 operator guides RU в новом чате

## 2026-08-12 — TZ007 P1 ALPHA-RUNBOOK

- `docs/ALPHA-RUNBOOK.md`: цель Alpha, роли, порядок дня Fake, ссылки TZ002–006 smokes
- Чеклист приёмки @owner (admin → match → director → judge → overlay/health/audit)
- Frozen: 4 teams single-elim, Fake primary; live blocked
- ROADMAP этап 6 уже in progress; трекер P1=done
- СТОП — P2 `alpha-dry-run.ps1` в новом чате

## 2026-08-12 — TZ007 старт

- TZ006 GATE closed; CURRENT_TASK → TZ007 Alpha; ждать P1/6

## 2026-08-12 — TZ006 P7 GATE closed

- `scripts/verify.ps1` → **VERIFY OK — TZ006** (75 pytest; frontends; agent; 0013 audit)
- `TZ006-OWNER-SMOKE.md` (≤25 мин, Fake OBS); Primary GATE §5 отмечен
- `tasks/006` status=done; ROADMAP этап 5 GATE closed; `live_twitch=blocked`
- Следующий для TL: **TZ007 Tournament Alpha**
- СТОП — коммиты только @owner

## 2026-08-12 — TZ006 P6 Audit log UI

- Director: блок «Журнал действий» (время, актор, действие, результат — RU)
- `GET /audit` публичное чтение для панели; refresh после scene/override + poll
- README + BROADCAST-HEALTH § audit; build OK
- СТОП — P7 verify + OWNER-SMOKE + GATE в новом чате

## 2026-08-12 — TZ006 P5 Director health panel

- Director: блок «Состояние эфира» (poll health) + delay checklist на одной странице
- RU статусы; agent offline / OBS offline — понятные подсказки; scene/override без регрессии
- Dashboard build OK
- СТОП — P6 audit UI в новом чате

## 2026-08-12 — TZ006 P4 Match health API

- `GET /api/v1/matches/{id}/health` — platform/agent/obs/overlay/game/broadcast
- Enum HEALTHY|DEGRADED|OFFLINE|UNKNOWN; Fake OBS → overall HEALTHY; `docs/BROADCAST-HEALTH.md`
- Unit + integration; overlay.updated_at для age
- СТОП — P5 director health panel в новом чате

## 2026-08-12 — TZ006 P3 Audit log backend

- Alembic `0013_match_audit_log`; `write_audit` + repo
- Writers: judge review/resolve/forfeit, director scene/override, organizer start, system.round_end
- `GET /api/v1/matches/{id}/audit` (organizer); unit + integration tests
- СТОП — P4 health aggregate в новом чате

## 2026-08-12 — TZ006 P2 Overlay scene polish

- 6 layout-компонентов: `apps/overlay/src/lib/scenes/*` (waiting/intro/teams/ingame/break/winner)
- `tournament_name` в overlay merge + snapshot; branding/watermark сохранены
- Build + vitest OK; unit merge OK
- СТОП — P3 audit log backend в новом чате

## 2026-08-12 — TZ006 P1 Broadcast delay checklist

- `docs/BROADCAST-DELAY.md` — OBS Stream Delay v1, ADR-024, без FFmpeg/Agent automation
- `GET /matches/{id}` → `configured_broadcast_delay_seconds` из tournament settings
- Director UI: блок «Задержка Twitch» + RU checklist; ссылки на templates README §3
- Dashboard build OK; pytest delay hint (skip без MySQL)
- СТОП — P2 overlay polish в новом чате

## 2026-08-12 — TZ006 старт

- TZ005 GATE closed; CURRENT_TASK → TZ006 Broadcast; ждать P1/7

## 2026-08-12 — TZ005 P7 GATE closed

- `scripts/verify.ps1` → **VERIFY OK — TZ005** (96 pytest; frontend builds; agent)
- `TZ005-OWNER-SMOKE.md` (≤25 мин, Fake only)
- Primary GATE §5 отмечен; `tasks/005` status=done; ROADMAP этап 4 GATE closed
- Следующий для TL: **TZ006 Broadcast Slice**
- СТОП — коммиты только @owner

## 2026-08-12 — TZ005 P6 Multi-tournament + wizard polish

- WizardNav на admin/teams/bracket/branding; пустые состояния (нет команд / неполная сетка)
- Smoke: `test_multi_tournament_smoke.py` — 2 published cups, teams/matches/invites изолированы
- `apps/dashboard/README.md` § «Admin: как провести турнир»
- СТОП — P7 verify + OWNER-SMOKE в новом чате

## 2026-08-12 — TZ005 P5 Fake start + staff links

- `POST /matches/{id}/start` (organizer) → live + ingame; Fake без CS2 VPS
- `POST /matches/{id}/staff-links` → judge/commentator invites + URLs
- Bracket UI: MatchOps — Старт + копирование ссылок (режиссёр/судья/комментатор)
- Pytest unit+integration; dashboard build OK
- СТОП — P6 в новом чате

## 2026-08-12 — TZ005 P4 Branding → overlay

- `tournament_branding` + Alembic 0012; PUT multipart logo/colors; public GET logo/bg
- Overlay merge `data.branding`; UI logo + accent; watermark STK сохранён
- СТОП — P5 в новом чате

## 2026-08-12 — TZ005 P3 / P2 / P1

- Bracket; teams/players; organizer auth + tournament CRUD

## 2026-08-12 — TZ004 / TZ003

- People / Production GATE
