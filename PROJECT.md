# StudentTournamentKit — hub проекта

> Платформа для дистанционных CS2-турниров с полупрофессиональной трансляцией.  
> Репозиторий: `BestCSTournaments`.

---

## Быстрый старт

1. [docs/launch/README.md](docs/launch/README.md) — **запуск по ролям** (сценарии + скрипты)
2. [overview/product.md](overview/product.md) — что строим
3. [docs/VISION.md](docs/VISION.md) — согласованное видение (полный лог калибровки)
4. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — техническая архитектура
5. [docs/ROADMAP.md](docs/ROADMAP.md) — этапы поставки
6. [AGENTS.md](AGENTS.md) — ИИ-команда в Cursor
7. [workers/sprint/CURRENT.md](workers/sprint/CURRENT.md) — активный спринт

---

## Профиль проекта

```yaml
project_name: StudentTournamentKit
short_name: STK
repo_slug: BestCSTournaments
owner: "<уточнить>"
primary_stack: "Python FastAPI + Svelte 5/SvelteKit + Go Director Agent + MySQL 8 + MatchZy/CSS"
team_scale: M
approach: vertical slices (not MVP stubs)
first_game: CS2 only
packages:
  - path: apps/api/
    role: backend
  - path: apps/overlay/
    role: broadcast overlay (Svelte)
  - path: apps/dashboard/
    role: director + organizer UI (Svelte)
  - path: apps/judge/
    role: judge mobile web (Svelte)
  - path: apps/director-agent/
    role: local OBS + WebRTC bridge (Windows)
  - path: infra/
    role: platform + game-server deploy
secrets_location: config/secrets/ — НЕ в workers/
verify_command: TBD (scripts/verify.ps1)
```

---

## Инфраструктура (кратко)

| Компонент | Где |
|-----------|-----|
| MySQL | **Рабочая:** удалённая managed MySQL (Timeweb). Параметры только в `.env`. Локальный compose-MySQL — запасной. См. [infra/platform/README.md](infra/platform/README.md) |
| Platform STK + MediaMTX | VPS-A на турнир (лучше не гасить) |
| CS2 dedicated | VPS-B из снимка диска; снос на ночь |
| OBS эфира + Agent | ПК с GPU (не CS2) |
| CS2 spectator + пульт | ПК режиссёра (другой город) |
| Выездной эфир от А до Я | [docs/TOURNAMENT-BROADCAST.md](docs/TOURNAMENT-BROADCAST.md) |

---

## Команда (уровень M)

| Роль | Папка |
|------|-------|
| Team Lead | `workers/team-lead/` |
| Developer | `workers/developer/` |
| Tester | `workers/tester/` |
| Documentarian | `workers/documentarian/` |
| DevOps | `workers/devops/` |

---

## Документация

| Раздел | Путь |
|--------|------|
| Продукт | [overview/](overview/README.md) |
| Видение (калибровка) | [docs/VISION.md](docs/VISION.md) |
| **Домены и слои** | [docs/LAYERS.md](docs/LAYERS.md) |
| **Инварианты / reconciliation** | [docs/INVARIANTS.md](docs/INVARIANTS.md) |
| Архитектура | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) **v2.1** |
| **Технологический стек** | [docs/TECH-STACK.md](docs/TECH-STACK.md) |
| Решения (ADR) | [docs/DECISIONS.md](docs/DECISIONS.md) |
| Roadmap | [docs/ROADMAP.md](docs/ROADMAP.md) |
| Исходный brief | [docs/TECH-LEAD-BRIEF.md](docs/TECH-LEAD-BRIEF.md) |
| ТЗ | [tasks/](tasks/README.md) |
| Выездной эфир | [docs/TOURNAMENT-BROADCAST.md](docs/TOURNAMENT-BROADCAST.md) |
| Выездной эфир — техника | [docs/TOURNAMENT-BROADCAST-IMPL.md](docs/TOURNAMENT-BROADCAST-IMPL.md) |
| Рофл 18+ · донаты · хаос | [docs/CHAOS-TOURNAMENT.md](docs/CHAOS-TOURNAMENT.md) · ТЗ [018](tasks/018_CHAOS-DONATIONS.md) |

---

## Активный спринт

**S002** — Документация видения зафиксирована → следующий эпик: Foundation / Game Slice.  
[workers/sprint/CURRENT.md](workers/sprint/CURRENT.md)

---

## Секреты и git

- Секреты в `config/secrets/` — в `.gitignore`
- Коммиты — только по @owner
