param([switch]$RefreshOnly)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$file = Join-Path $root 'README.md'
$dir = Join-Path $root 'docs/screenshots'
$shots = [ordered]@{
    'powerbi-overview' = 'Power BI - Executive overview'
    'powerbi-sales' = 'Power BI - Sales performance'
    'powerbi-inventory' = 'Power BI - Inventory and warehouse analytics'
    'streamlit-overview' = 'Streamlit - Executive overview'
    'streamlit-trends' = 'Streamlit - Daily revenue and available stock over time'
    'streamlit-sales' = 'Streamlit - Sales performance and customer metrics'
    'streamlit-rankings' = 'Streamlit - Revenue by region and top products'
    'streamlit-inventory' = 'Streamlit - Stock levels in Berlin and Hamburg'
    'analyst-en' = 'Ask DataHub AI - Total revenue in English'
    'analyst' = 'Ask DataHub AI - Regional ranking in German and language options'
    'airflow' = 'Airflow - Successful edh_ingest run with six tasks'
}
function Update-ReportGallery {
    $text = [IO.File]::ReadAllText($file)
    $nl = if ($text.Contains("`r`n")) { "`r`n" } else { "`n" }
    $anchor = '## Explore the demo'
    if (!$text.Contains($anchor)) { throw 'README demo heading missing' }
    $text = $text -replace '(?s)<!-- edh-start -->.*?<!-- edh-end -->\r?\n\r?\n',''
    $lines = @()
    foreach ($key in $shots.Keys) {
        if (Test-Path -LiteralPath (Join-Path $dir "$key.png") -PathType Leaf) {
            $lines += "![$($shots[$key])](docs/screenshots/$key.png)"
        }
    }
    if ($lines.Count) {
        $section = @('<!-- edh-start -->','## Dashboard gallery','',$lines[0],'')
        if ($lines.Count -gt 1) {
            $section += @('<details>','<summary>View more screenshots</summary>','')
            foreach ($line in ($lines | Select-Object -Skip 1)) { $section += @($line,'') }
            $section += @('</details>','')
        }
        $section += @('<!-- edh-end -->','','')
        $text = $text.Insert($text.IndexOf($anchor), ($section -join $nl))
    }
    if ($text -cne [IO.File]::ReadAllText($file)) {
        [IO.File]::WriteAllText($file,$text,[Text.UTF8Encoding]::new($false))
    }
}
if ($RefreshOnly) { Update-ReportGallery; return }
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition 'public static class EdhCapture { [System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetClipboardSequenceNumber(); }'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Write-Host 'Exclude account details, tabs, secrets and personal information.'
foreach ($key in $shots.Keys) {
    $dest = Join-Path $dir "$key.png"
    if (Test-Path -LiteralPath $dest) { Write-Host "Keeping $dest"; continue }
    while ($true) {
        Write-Host $shots[$key] -ForegroundColor Cyan
        $seq = [EdhCapture]::GetClipboardSequenceNumber()
        $choice = Read-Host 'Use Win+Shift+S to crop this view, then return and press Enter. S skips, Q finishes'
        if ($choice -eq 'q') { Update-ReportGallery; return }
        if ($choice -eq 's') { break }
        if ($seq -eq [EdhCapture]::GetClipboardSequenceNumber() -or ![Windows.Forms.Clipboard]::ContainsImage()) {
            Write-Host 'No new clipboard image found. Try again.'
            continue
        }
        $img = [Windows.Forms.Clipboard]::GetImage()
        if (!$img) { continue }
        try {
            if ((Read-Host "Save $($img.Width) x $($img.Height) as $key.png? Enter Y to accept") -ne 'y') { continue }
            $img.Save($dest,[Drawing.Imaging.ImageFormat]::Png)
        } finally { $img.Dispose() }
        Update-ReportGallery
        break
    }
}
Update-ReportGallery
Write-Host 'Review your screenshots and git diff before staging. Nothing was pushed.'
