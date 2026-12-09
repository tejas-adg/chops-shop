param(
    [Parameter(Mandatory)][string] $Note,
    [string] $Config = (Join-Path $env:LOCALAPPDATA 'ChopWorkbenchLink/config.json')
)
$ErrorActionPreference = 'Stop'
$key = (Get-Content -LiteralPath $Config -Raw | ConvertFrom-Json).token
$result = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18764/note' -Headers @{Authorization="Bearer $key"} -ContentType 'text/plain; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($Note)) -TimeoutSec 50
if (-not $result.acknowledged) { throw 'Workbench did not acknowledge the note.' }
'Workbench acknowledged'
