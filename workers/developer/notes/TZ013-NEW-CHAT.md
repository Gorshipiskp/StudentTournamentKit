# TZ013 — NEW CHAT P1 (копипаст)

```text
Проект: BestCSTournaments.

Роль: Developer · workers/developer/.
L1: TZ013 §0+§1+§2 Frozen · ранбук только §P1/5 · CURRENT_TASK.
ТЗ: tasks/013_PLAYER-IDENTITY.md.
Ранбук: workers/developer/notes/TZ013-PROMPT-RUNBOOK.md — §P1/5.

Промпт 1/5 — SteamID в составе (вертикаль: парсер + уникальность + поле в «Командах»).

Делать:
- Парсер ID64 и ссылки /profiles/7656…
- create/PATCH: нормализация; один SteamID на турнир
- UI команд: поле Steam, статусы «привязан» / «нет»

Не делать: фото, Steam Web API, вайтлист, HUD, OAuth.

DoD: ID виден после перезагрузки; дубль/мусор — понятная ошибка; без Steam игрок-черновик ок.

После: WORKLOG; P1=done; стоп — P2 новый чат. Коммиты @owner.
```
