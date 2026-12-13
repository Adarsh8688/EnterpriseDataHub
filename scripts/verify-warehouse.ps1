$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $output = New-Item -ItemType Directory -Force -Path 'artifacts/dbt'
    $mount = "$($output.FullName):/project/target"
    $compose = @('compose', '--profile', 'analytics', 'run', '--rm', '-T', '-v', $mount, 'dbt')

    docker compose --profile analytics build dbt
    if ($LASTEXITCODE -ne 0) { throw 'dbt image build failed' }

    docker @compose source freshness
    if ($LASTEXITCODE -ne 0) { throw 'Source freshness check failed' }

    docker @compose build --vars '{verify_demo: true}'
    if ($LASTEXITCODE -ne 0) { throw 'Warehouse build or reconciliation failed' }
    Copy-Item 'artifacts/dbt/run_results.json' 'artifacts/dbt/build_results.json' -Force

    docker @compose docs generate
    if ($LASTEXITCODE -ne 0) { throw 'Documentation generation failed' }
    python scripts/prepare_dbt_docs.py artifacts/dbt/index.html
    if ($LASTEXITCODE -ne 0) { throw 'Documentation preparation failed' }
    foreach ($file in 'index.html', 'manifest.json', 'catalog.json', 'sources.json', 'build_results.json') {
        Get-Item -LiteralPath (Join-Path $output.FullName $file) | Select-Object Name, Length
    }
}
finally {
    Pop-Location
}
