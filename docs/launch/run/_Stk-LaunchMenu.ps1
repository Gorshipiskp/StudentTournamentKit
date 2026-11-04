# Внутреннее меню для docs/launch/run — простой язык, без параметров в командной строке.
# Автоматизация (редко): $env:STK_LAUNCH_NONINTERACTIVE = "1"

function Test-StkLaunchNonInteractive {
    $v = $env:STK_LAUNCH_NONINTERACTIVE
    if ([string]::IsNullOrWhiteSpace($v)) { return $false }
    return @("1", "true", "yes") -contains $v.Trim().ToLower()
}

function Write-StkLaunchHeader {
    param([string]$Title)
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host $Title -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host ""
}

function Read-StkLaunchChoice {
    param(
        [string]$Prompt,
        [string]$Default = "1"
    )
    $raw = Read-Host $Prompt
    if ([string]::IsNullOrWhiteSpace($raw)) {
        return $Default
    }
    return $raw.Trim()
}

function Get-StkMatchIdFromMenu {
    param(
        [ValidateSet("Fake", "LiveCs2")]
        [string]$Purpose
    )

    if (Test-StkLaunchNonInteractive) {
        if ($Purpose -eq "LiveCs2") { return "m_live_cs2" }
        return "m_alpha"
    }

    Write-StkLaunchHeader "Матч"

    if ($Purpose -eq "Fake") {
        Write-Host "Сейчас поднимем панели для репетиции (без настоящей игры)."
        Write-Host ""
        Write-Host "  1) Учебная репетиция — рекомендуется, если вы в первый раз"
        Write-Host "  2) Второй учебный вариант (то же самое, другой код матча)"
        Write-Host "  3) Матч уже создан в админке — вставлю его код"
        Write-Host ""
        $c = Read-StkLaunchChoice "Нажмите Enter для варианта 1 или введите 1, 2 или 3" "1"
        switch ($c) {
            "1" { return "m_alpha" }
            "2" { return "m_dev" }
            "3" {
                $id = Read-Host "Код матча из админки (скопируйте как есть)"
                if ([string]::IsNullOrWhiteSpace($id)) {
                    throw "Код матча не введён. Запустите скрипт снова или нажмите Enter на шаге 1."
                }
                return $id.Trim()
            }
            default {
                Write-Host "Выбран неизвестный пункт — запускаю учебную репетицию." -ForegroundColor Yellow
                return "m_alpha"
            }
        }
    }

    Write-Host "Сейчас поднимем настоящий игровой сервер на этом компьютере."
    Write-Host ""
    Write-Host "  1) Стандартный живой матч на этом ПК — рекомендуется"
    Write-Host "  2) Матч уже есть в админке — вставлю его код"
    Write-Host ""
    $c = Read-StkLaunchChoice "Нажмите Enter для варианта 1 или введите 1 или 2" "1"
    switch ($c) {
        "1" { return "m_live_cs2" }
        "2" {
            $id = Read-Host "Код матча из админки"
            if ([string]::IsNullOrWhiteSpace($id)) {
                throw "Код матча не введён."
            }
            return $id.Trim()
        }
        default {
            Write-Host "Запускаю стандартный живой матч." -ForegroundColor Yellow
            return "m_live_cs2"
        }
    }
}

function Invoke-StkMainLaunchMenu {
    if (Test-StkLaunchNonInteractive) {
        return "Fake"
    }

    Write-StkLaunchHeader "StudentTournamentKit — запуск"

    Write-Host "Что вы хотите сделать?"
    Write-Host ""
    Write-Host "  1) Репетиция турнира без игры (первый раз — сюда)"
    Write-Host "  2) Настоящая игра CS2 на этом компьютере"
    Write-Host "  3) Панель с кнопками (всё включать и выключать вручную)"
    Write-Host "  4) Проверить, отвечает ли система"
    Write-Host "  5) Полная техническая проверка перед обновлением кода"
    Write-Host "  6) Выйти"
    Write-Host ""

    $c = Read-StkLaunchChoice "Нажмите Enter для репетиции (1) или введите номер" "1"

    switch ($c) {
        "1" { return "Fake" }
        "2" { return "LiveCs2" }
        "3" { return "DevDesk" }
        "4" { return "Health" }
        "5" { return "Verify" }
        "6" { return "Exit" }
        default {
            Write-Host "Не понял — открою репетицию." -ForegroundColor Yellow
            return "Fake"
        }
    }
}

function Confirm-StkLaunchProceed {
    param([string]$MatchId, [string]$What)
    if (Test-StkLaunchNonInteractive) { return }

    Write-Host ""
    Write-Host "Будет запущено: $What" -ForegroundColor Green
    Write-Host "Код матча для ссылок: $MatchId"
    Write-Host "Откроются несколько окон — не закрывайте их до конца работы."
    Write-Host ""
    $ok = Read-StkLaunchChoice "Нажмите Enter чтобы продолжить или N чтобы отменить" ""
    if ($ok -match "^[nN]") {
        throw "Отменено."
    }
}
