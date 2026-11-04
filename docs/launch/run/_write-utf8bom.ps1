$dir = $PSScriptRoot
Get-ChildItem $dir -Filter "*.ps1" | ForEach-Object {
    $c = Get-Content -LiteralPath $_.FullName -Raw -Encoding UTF8
    $utf8Bom = New-Object System.Text.UTF8Encoding $true
    [System.IO.File]::WriteAllText($_.FullName, $c, $utf8Bom)
}
Write-Host "bom-ok"
