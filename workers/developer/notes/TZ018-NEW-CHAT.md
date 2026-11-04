# TZ018 — NEW CHAT P1 (копипаст)

```text
Проект: BestCSTournaments.

Роль: Developer · workers/developer/.
L1: TZ018 §0 + §2 frozen F1 F4 F5 F6 · docs/CHAOS-TOURNAMENT.md · ранбук §P1/5.
ТЗ: tasks/018_CHAOS-DONATIONS.md.
Ранбук: workers/developer/notes/TZ018-PROMPT-RUNBOOK.md — §P1/5.

Промпт 1/5 — Каталог + режиссёр «Запустить сейчас» + broadcast на overlay.

Делать:
- chaos_mode на матч; каталог broadcast-событий
- POST chaos/fire source=director: любое событие вне очереди (F5), без кулдауна донатов (F4)
- Пульт: «Запустить сейчас» на каждой строке каталога
- Overlay data.chaos.active; audit
- Lab/Fake fire без webhook; non-chaos → отказ

Не делать: webhook кассы, очередь FIFO, Bridge game.

DoD: director fire caster_letter → титр+таймер; audit director; F5 регресс.

После: WORKLOG; P1=done; P2 новый чат. Коммиты @owner.
```
