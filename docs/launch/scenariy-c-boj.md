# Сценарий C — боевой турнир (серверы и несколько ПК)

Подробная схема железа: [TOURNAMENT-BROADCAST.md](../TOURNAMENT-BROADCAST.md).

## Порядок в день матча

1. [roles/vps-a-platforma.md](roles/vps-a-platforma.md) — платформа в интернете  
2. [roles/organizator.md](roles/organizator.md) — турнир и **живой** матч в админке  
3. [roles/vps-b-cs2.md](roles/vps-b-cs2.md) — игровой сервер  
4. ПК с OBS и режиссёр — [roles/rezhisser.md](roles/rezhisser.md)  
5. [roles/kommentatory.md](roles/kommentatory.md) · [roles/sudya.md](roles/sudya.md) · [roles/igroki.md](roles/igroki.md)

На ноутбуке для **отладки** интерфейса (не вместо сервера в бою) можно снова запустить `00-zapusk.ps1` и репетицию — но боевая админка открывается по **вашему домену** в интернете, не по `127.0.0.1`.
