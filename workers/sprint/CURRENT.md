# Спринт S010

> Оркестратор: [ORCHESTRATOR.md](ORCHESTRATOR.md) · токены: [TOKEN-HYGIENE.md](../TOKEN-HYGIENE.md)

---

## Активный спринт

| Поле | Значение |
|------|----------|
| **ID** | S010 |
| **Фокус** | TZ010 **gate_ready** (owner smoke); live WHIP/CS2 parallel |
| **Начало** | 2026-08-12 |
| **Цель** | Live комментаторам: OBS WHIP → MediaMTX → WHEP; Fake CI сохранён |

---

## Сейчас открыть вкладки

1. `@owner` — [TZ016-OWNER-SMOKE.md](../developer/notes/TZ016-OWNER-SMOKE.md) → `done`
2. `@owner` — [TZ010-OWNER-SMOKE.md](../developer/notes/TZ010-OWNER-SMOKE.md) → `production_ready=done`
3. `@owner` — [TZ011-OWNER-SMOKE.md](../developer/notes/TZ011-OWNER-SMOKE.md) → `live_whip=done`
4. `@owner` — [TZ009-OWNER-SMOKE.md](../developer/notes/TZ009-OWNER-SMOKE.md) → `live_cs2_local=done` (если ещё open)
5. `@owner` — [TZ017-OWNER-SMOKE.md](../developer/notes/TZ017-OWNER-SMOKE.md) → `done`
6. `team-lead` — Twitch или BestTvGU; коммиты только @owner

---

## Очередь оркестратора

| slug | Задача | Зависит от | Статус |
|------|--------|------------|--------|
| developer | TZ010 Production Ready | P6 gate_ready | **done** (ждёт owner smoke) |
| owner | TZ010-OWNER-SMOKE → production_ready=done | gate_ready | **ready** |
| developer | TZ011 OBS WHIP / MediaMTX | P6 gate_ready | **done** (ждёт owner smoke) |
| owner | TZ011-OWNER-SMOKE → live_whip=done | gate_ready | **ready** |
| owner | TZ009-OWNER-SMOKE → live_cs2_local=done | gate_ready | **ready** |
| owner | TZ007 Alpha Fake smoke (если open) | — | ready |
| team-lead | После live_whip / live_cs2_local: Twitch или TZ010 | owner smoke | pending |
| developer | TZ013 SteamID + аватар игрока | P5 GATE | **done** (gate_ready; ждёт owner smoke) |
| developer | TZ014 Вайтлист CS2 | TZ013 | **done** (gate_ready; ждёт owner smoke) |
| developer | TZ015 Карточки + авто-MVP | TZ013 | **done** (gate_ready; ждёт owner smoke) |
| developer | TZ016 Выездной эфир | TZ011 · TZ009 | **done** (gate_ready; ждёт owner smoke) |
| owner | TZ016-OWNER-SMOKE → done | gate_ready | **ready** |
| developer | TZ017 Переходы сцен overlay+OBS | TZ016 F1 | **done** (gate_ready; ждёт owner smoke) |
| owner | TZ017-OWNER-SMOKE → done | gate_ready | **ready** |
| developer | Аудит кода 10 промптов | — | **done** |
| developer | UX удобство 5 промптов | — | **done** |
| developer | TZ018 Рофл 18+ chaos/donations | — | **ready** (P0 — P1 новый чат) |

---

## Журнал (новые сверху)

2026-12-29 team-lead — По запросу владельца проведён аудит Studio. Обновлены интерфейсы ролей, выбор и архив карт. Перед эфиром остаётся закрытая проверка с физическими устройствами. [Результаты](../../docs/studio/ux-audit.html).

2026-12-21 team-lead — Удалённое управление наблюдателем с проверкой активного окна. На площадке проверить F8 и целевого игрока в GOTV. [Инструкция](../../docs/studio/network.md).

2026-12-21 team-lead — STK Network и Bridge 0.6.0. Совместный тест выделенного сервера и OBS на одном ПК прошёл до архива, остаются физическая сеть и сбой выхода сервера. [Порядок репетиции](../../docs/studio/network.md).

2026-12-21 team-lead — STK.Bridge 0.5.1 проверен на выделенном CS2 с ботами и временной Studio. Открыта проблема завершения процесса с CounterStrikeSharp. [Отчёт](../../docs/studio/server-check.md).

```text
2026-12-21 team-lead: STK.Bridge 0.5.0 и Studio прошли обмен командами на стенде. Добавлены редактор оформления и срок доступа. Публичный эфир не запускался.
2026-12-21 team-lead: STK Studio в apps/studio. Репетиция в Chrome пройдена. Отчёт docs/studio/STK-Studio.pdf. Осталась проверка CS2, GOTV, OBS и видео на оборудовании.
2026-12-18 team-lead: доработаны макеты составов, выбора карт и закупки, обновлён PDF. Рабочий оверлей не менялся.
2026-12-18 team-lead: аудит турнира и макеты в docs/audit-2026-12-18/. Готовность к открытому эфиру не подтверждена. Очередь не менялась.
2026-12-18 team-lead: изучил проект, прошли 186 модульных тестов API. Живой матч и эфир не запускал, очередь без изменений.
2026-08-26 developer: UX P5/5 — ошибки сети/сервера по-человечески, пустые экраны; волна UX закрыта
2026-08-26 developer: UX P4/5 — команды/сетка/оформление: следующий шаг сверху и внизу; дальше P5 ошибки
2026-08-26 developer: UX P3/5 — судья: что делать; комментатор: картинка и звук; дальше P4 админка
2026-08-26 developer: UX P2/5 — пульт: что нажать сейчас, статус эфира без жаргона; дальше P3 судья/watch
2026-08-26 developer: UX P1/5 — дом два пути, запуск матча шагами, «Настройки»; дальше P2 пульт
2026-08-26 developer: аудит P10/10 — Fake verify OK; лаборатория без секрета в адресе; аудит закрыт
2026-08-26 developer: аудит P9/10 — очередь событий не валит HTTP; сокеты без висящих задач; дальше P10 сводка
2026-08-26 developer: аудит P8/10 — приглашение не в адресной строке; токен режиссёра на свой матч; сокет судьи без лишних переподключений; дальше P9 тесты
2026-08-26 developer: аудит P7/10 — nginx /api без обрезки; порты БД/API только localhost; .dem не в git; дальше P8 дашборд
2026-08-26 developer: аудит P6/10 — .env только в проекте; диагностика без пароля в URL; дальше P7 инфра
2026-08-26 developer: аудит P5/10 — HMAC до 404; повтор event_id не 500; вайтлист только SteamID64; дальше P6 админка
2026-08-26 developer: аудит P4/10 — очередь сдвига без старых кадров; WS без лишних сокетов; WHEP/signaling рвутся при уходе; дальше P5 ingest
2026-08-26 developer: аудит P3/10 — ping агента 20с; таймер резки не срывается повторным desired; OBS disconnect; дальше P4 оверлей
2026-08-26 developer: аудит P2/10 — сцена/табло только режиссёр или организатор; OBS GET/WS открыты; дальше P3 агент
2026-08-26 developer: аудит P1/10 — закрыты мутации без логина (матч/серверы/инвайты/пауза/probe); секреты без 500; дальше P2 пульт
2026-08-16 developer: TZ017 P4 gate_ready — OWNER-SMOKE + verify Fake; @owner smoke → done
2026-08-16 developer: TZ017 P3 done — desired delay + STK заставка в шаблоне; дальше P4 GATE (новый чат)
2026-08-16 developer: TZ017 P2 done — агент режет через 280 мс STK/Fade; дальше P3 delay+заставка (новый чат)
2026-08-16 developer: TZ017 P1 done — шторка lab 280 мс; дальше P2 агент/OBS (новый чат)
2026-08-16 developer: TZ017 P0 — ТЗ+ранбук M=4 шторка+OBS STK; дальше P1 lab (новый чат)
2026-08-15 developer: дефьюз 5с/10с + отмена; C4 не сбрасывается; Bridge 0.3.11
2026-08-15 developer: оверлей — фраг/эйс/урон; Bridge 0.3.10; бомба не сбрасывается
2026-08-15 developer: скрипты — verify.ps1 OK; verify.sh twin GATE; live-cs2-local Bridge 0.3.9
2026-08-15 developer: админ «Состояние» — диагностика база/эфир/сервер/матч с «что сделать»
2026-08-15 developer: тесты карточек/покупки — overlay 42, Bridge 22, API unit ок; живой dedicated/API всё ещё down
2026-08-15 developer: проверка сервер/матч/UI — dedicated нет, API down, фронты down; Bridge DLL на DS устарела
2026-08-15 developer: проверка эфира — MediaMTX+SRT 8890 ок; API/nginx down; никто не публикует stk/cs2
2026-08-15 developer: карточки — колонки слева/справа, без жаргона гранат; центр кадра свободен
2026-08-15 developer: карточки live buy — Bridge 0.3.9 ItemPickup + оверлей −$/оружие; @owner copy DLL
2026-08-15 developer: /admin/env — правки .env + export/import (секреты скрыты)
2026-08-15 developer: Bridge 0.3.8 — RCON stk_matchid без рестарта DS; @owner copy DLL
2026-08-15 developer: TZ016 — общий сдвиг оверлея на пульте (0–8 с); @owner smoke
2026-08-15 developer: TZ016 P6 gate_ready — OWNER-SMOKE + verify Fake; @owner smoke → done
2026-08-15 developer: TZ016 P5 — OBS CS2 local/remote на ingame; минута≠база; дальше P6 GATE (новый чат)
2026-08-15 developer: TZ016 P4 — WHEP звук CS если OBS отдал; Fake без аудио; дальше P5 OBS ingame (новый чат)
2026-08-15 developer: TZ016 P3 — cs2-up отказ без секретов; linux plugins dry-run; дальше P4 звук watch (новый чат)
2026-08-15 developer: TZ016 P2 — compose.broadcast без mysql; F10 отказ; дальше P3 cs2-up (новый чат)
2026-08-15 developer: TZ016 P1 — MediaMTX srt+cs2/; WHIP stk/ жив; дальше P2 compose боя (новый чат)
2026-08-15 developer: TZ016 P0 — ТЗ+ранбук M=6 выездной эфир; дальше P1 MediaMTX cs2/ (новый чат)
2026-08-15 developer: выездной эфир задокументирован — docs/TOURNAMENT-BROADCAST.md (2 VPS, база ~5 с)
2026-08-14 developer: TZ015 P5 gate_ready — OWNER-SMOKE + VERIFY OK Fake; @owner smoke → done
2026-08-14 developer: TZ015 P4 done — авто-MVP вместе с round_win; дальше P5 GATE (новый чат)
2026-08-14 developer: TZ015 P3 done — режиссёр Скрыть/Авто/Всегда; дальше P4 авто-MVP (новый чат)
2026-08-14 developer: TZ015 P2 done — Bridge players[] + сшивка Steam на overlay; дальше P3 режиссёр (новый чат)
2026-08-14 developer: TZ015 P1 done — полоска карточек overlay+lab мок; Fake players после LoadMatch; дальше P2 Bridge (новый чат)
2026-08-14 developer: TZ014 P5 gate_ready — OWNER-SMOKE + VERIFY OK Fake; @owner smoke → done
2026-08-14 developer: TZ014 P4 done — статусы apply + красным без Steam + warn пустого live; дальше P5 GATE (новый чат)
2026-08-14 developer: TZ014 P3 done — start-live шлёт список + спек + «Обновить на сервере»; дальше P4 статусы (новый чат)
2026-08-14 developer: TZ014 P2 done — Bridge кикает чужих («нет в составе матча»); дальше P3 start-live+спек (новый чат)
2026-08-14 developer: TZ014 P1 done — SetPlayerAllowlist + Fake + «Кто может зайти»; дальше P2 Bridge kick (новый чат)
2026-08-14 developer: TZ013 P5 gate_ready — OWNER-SMOKE + VERIFY OK Fake; @owner smoke → done
2026-08-14 developer: TZ013 P4 done — заглушка+подписи+avatar_url Platform; дальше P5 GATE (новый чат)
2026-08-14 developer: TZ013 P3 done — Steam avatar cache+кнопка; своё фото важнее; дальше P4 статусы (новый чат)
2026-08-14 developer: TZ013 P2 done — своё фото BLOB+GET+превью в Командах; дальше P3 Steam (новый чат)
2026-08-14 developer: TZ013 P1 done — SteamID парсер+уникальность+поле в Командах; дальше P2 фото (новый чат)
2026-08-14 developer: ТЗ 013–015 ready — Steam/аватар, вайтлист сервера, карточки+MVP; старт с TZ013 P1
2026-08-14 developer: TZ012 P5 done — docs/OWNER-SMOKE; gate_ready; @owner smoke → done
2026-08-14 developer: TZ012 P4 done — polish/pulse/copy/?match=/stack preset; дальше P5 docs/GATE (новый чат)
2026-08-14 developer: TZ012 P3 done — MatchPanel + platform proxy + live-cs2; дальше P4 polish (новый чат)
2026-08-12 developer: Admin UI simplify — action-first; mobile stepper; MatchOps compact; build OK
2026-08-12 developer: TZ010 P6 gate_ready — VERIFY OK Fake; @owner TZ010-OWNER-SMOKE → production_ready=done; TL Twitch/BestTvGU
2026-08-12 developer: TZ010 P5 done — OWNER-SMOKE draft + 2nd tournament checklist; дальше P6 verify/GATE (новый чат)
2026-08-12 developer: TZ010 P4 done — docs/UPDATE.md (git pull/migrate/profiles); дальше P5 second tournament (новый чат)
2026-08-12 developer: TZ010 P3 done — PRODUCTION-RECOVERY; Failure B = Go+pointer; pytest A–E OK; дальше P4 update (новый чат)
2026-08-12 developer: TZ010 P2 done — PRODUCTION-RUNBOOK hub; дальше P3 recovery (новый чат)
2026-08-12 developer: TZ010 P1 done — RECON: hub missing; Failure B already in Go; дальше P2 PRODUCTION-RUNBOOK (новый чат)
2026-08-12 developer: TZ011 P6 gate_ready — VERIFY OK Fake; OWNER-SMOKE ready; @owner → live_whip=done; TL Twitch/TZ010
2026-08-12 developer: TZ011 P5 done — live_whip docs/scripts; no --live-webrtc default; OWNER-SMOKE draft; дальше P6 verify/GATE (новый чат)
2026-08-12 developer: TZ011 P4 done — /watch WHEP default + fake/mock; waiting WHIP UX; дальше P5 docs (новый чат)
2026-08-12 developer: TZ011 P3 done — whip-publish/whep-play + mediamtx-auth; max2=429; tests OK; дальше P4 /watch WHEP (новый чат)
2026-08-12 developer: TZ011 P2 done — ADR-037 + WEBRTC-CONTRACT protocol 1/2; дальше P3 credentials API (новый чат)
2026-08-12 developer: TZ011 P1 done — MediaMTX whip profile + WHEP lab OK; ADR-037 draft; SPIKE WHIP∥Twitch=dual-output; дальше P2 новый чат
2026-08-12 developer: TZ009 P6 gate_ready — OWNER-SMOKE ready; DS down; @owner → live_cs2_local=done; TL Twitch/TZ010
2026-08-12 developer: TZ009 P5 done — VERIFY OK Fake (TZ009 banner; no CS2 DS); дальше P6 OWNER-SMOKE/GATE
2026-08-12 developer: TZ009 P4 done — OWNER-SMOKE draft + LOCAL-CS2/ALPHA-LIVE/organizer; дальше P5 verify
2026-08-12 developer: TZ009 P3 done — start-live + MatchOps; Fake /start OK; дальше P4 docs/smoke draft
2026-08-12 developer: TZ009 P2 done — Bridge 0.2.0 CSS round_*/score → Platform; DLL on DS; owner restart for live smoke; дальше P3
2026-08-12 developer: TZ009 P1 done — RECON gaps + GATE events (heartbeat+round_end); дальше P2 Bridge hooks
2026-08-12 team-lead/dev: S010 — TZ009 Live CS2 Local runbook M=6; Production Ready → TZ010; developer ready P1
2026-08-12 owner: live blockers lifted — live_obs=done; live_cs2_local/live_twitch=ready; пробный матч @owner
2026-08-12 owner/dev: TZ008 GATE closed — live_webrtc=done; real OBS+RTC; encode bump 1080p/3500k; next TZ009
2026-08-12 developer: TZ008 P5 done — OWNER-SMOKE; VERIFY OK; gate_ready; VCam OK; /watch ждёт @owner (Docker down)
2026-08-12 developer: TZ008 P4 done — VERIFY OK TZ008 Fake CI; live_track unit; дальше P5 OWNER-SMOKE
2026-08-12 developer: TZ008 P3 done — director.md + Agent §4c Live Virtual Cam + ALPHA-LIVE-TRACKS; дальше P4
2026-08-12 developer: TZ008 P2 done — LiveTrack FFmpeg dshow→VP8→Pion; --live-webrtc; go test OK; дальше P3
2026-08-12 developer: TZ008 P1 done — WEBRTC-CONTRACT Live + spike OBS Virtual Camera; дальше P2
2026-08-12 team-lead/dev: S009 — TZ008 Live WebRTC runbook M=5; Production Ready → TZ009
```
