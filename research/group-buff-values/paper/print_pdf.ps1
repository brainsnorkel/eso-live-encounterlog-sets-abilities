# Print paper.html to paper.pdf with a headless Chrome or Edge (A4, the page's own print styles).
#   pwsh -File print_pdf.ps1 [-Browser <path to chrome.exe or msedge.exe>]
param(
    [string]$Browser = "C:\Program Files\Google\Chrome\Application\chrome.exe"
)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$pdf = Join-Path $here "paper.pdf"
# A relative link (the blind pass's files) would be printed as a file:/// address that names this folder, so the
# copy that is printed has them on the site's address. The page's own #section links stay as they are.
$online = ((Get-Content (Join-Path $here "paper.src.md") -Encoding utf8 | Where-Object { $_ -match '^online:' } | Select-Object -First 1) -replace '^online:\s*', '').Trim()
if ($online -notmatch '^https://.+/$') { throw "no online address in paper.src.md" }
$copy = Join-Path $here "paper.print.html"
$html = [System.IO.File]::ReadAllText((Join-Path $here "paper.html"))
$html = [regex]::Replace($html, 'href="(?!https?:|#|mailto:|data:)([^"]+)"', { param($m) 'href="' + $online + $m.Groups[1].Value + '"' })
[System.IO.File]::WriteAllText($copy, $html, (New-Object System.Text.UTF8Encoding $false))
$url = "file:///" + (($here -replace '\\', '/') -replace ' ', '%20') + "/paper.print.html"
$profile = Join-Path ([System.IO.Path]::GetTempPath()) "paper-print-profile"
if (Test-Path $pdf) { Remove-Item $pdf -Confirm:$false }
$p = Start-Process -FilePath $Browser -Wait -PassThru -NoNewWindow -ArgumentList @(
    "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=15000",
    "--user-data-dir=`"$profile`"", "--print-to-pdf=`"$pdf`"", "`"$url`"")
Remove-Item $copy -Confirm:$false
if ($p.ExitCode -ne 0 -or -not (Test-Path $pdf)) { throw "the browser did not write $pdf (exit $($p.ExitCode))" }
"{0}: {1:N0} bytes" -f $pdf, (Get-Item $pdf).Length
