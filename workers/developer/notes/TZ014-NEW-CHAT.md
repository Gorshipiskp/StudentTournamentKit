# TZ014 — NEW CHAT P1 (копипаст)

```text
Проект: BestCSTournaments.

Роль: Developer · workers/developer/.
L1: TZ014 §0+§1+§2 Frozen · ранбук только §P1/5 · CURRENT_TASK.
ТЗ: tasks/014_SERVER-ALLOWLIST.md.
Ранбук: workers/developer/notes/TZ014-PROMPT-RUNBOOK.md — §P1/5.
Зависимость: TZ013 SteamID в составе.

Промпт 1/5 — Контракт + Fake-команда + блок «Кто может зайти» (ещё без кика на DS).

Делать:
- Один механизм (MatchZy roster или kick Bridge) — в WORKLOG
- CONTRACT SetPlayerAllowlist { steam_ids }
- Fake ack; админка показывает состав пустят/нет

Не делать: raw RCON; живой kick (P2); слово whitelist в UI.

DoD: CONTRACT есть; Fake не падает; на матче виден список.

После: WORKLOG; P1=done; стоп — P2 новый чат. Коммиты @owner.
```
