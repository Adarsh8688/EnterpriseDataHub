[CmdletBinding()]
param([switch]$CopyPassword)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$settings = Get-Content -LiteralPath (Join-Path $root '.env')
$password = ($settings | Where-Object { $_ -match '^POWERBI_PASSWORD=' } | Select-Object -Last 1) -replace '^POWERBI_PASSWORD=', ''
if ($env:POWERBI_PASSWORD) { $password = $env:POWERBI_PASSWORD }
if (-not $password) { throw 'Run python scripts/configure.py first.' }
if ($CopyPassword) {
    Set-Clipboard -Value $password
    Write-Output 'Password copied. Overwrite the clipboard after signing in.'
    return
}
$port = ($settings | Where-Object { $_ -match '^POWERBI_PORT=' } | Select-Object -Last 1) -replace '^POWERBI_PORT=', ''
if ($env:POWERBI_PORT) { $port = $env:POWERBI_PORT }
if (-not $port) { $port = '15432' }
$psql = Get-Command psql.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source
if (-not $psql) {
    $psql = Get-ChildItem -Path "$env:ProgramFiles\PostgreSQL\*\bin\psql.exe" |
        Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $psql) { throw 'PostgreSQL client psql.exe is required for verification.' }
$prior = $env:PGPASSWORD
try {
    $env:PGPASSWORD = $password
    & $psql -X -w -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $port -U hub_powerbi -d enterprisehub -f (Join-Path $root 'scripts/verify_powerbi.sql')
    if ($LASTEXITCODE -ne 0) { throw 'Power BI connection or permission check failed.' }
} finally {
    $env:PGPASSWORD = $prior
}
