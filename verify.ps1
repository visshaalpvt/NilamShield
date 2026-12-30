# NilamShield Windows verification. Synthetic data only.
Set-Location $PSScriptRoot
$missing = @('py','tesseract','pdftoppm') | Where-Object { -not (Get-Command $_ -ErrorAction SilentlyContinue) }
if ($missing) { Write-Host "Not on PATH: $($missing -join ', '). See WINDOWS.md."; exit 1 }
if (-not ((& tesseract --list-langs 2>&1 | Out-String) -match '(?m)^eng\s*$')) { Write-Host 'Tesseract English data is missing.'; exit 1 }
if (-not (Test-Path .venv)) { & py -3.12 -m venv .venv }
if (-not (Test-Path .venv\Scripts\python.exe)) { Write-Host 'Could not create the environment. Is Python 3.12 installed?'; exit 1 }
$python = '.venv\Scripts\python.exe'
& $python -m pip install -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { Write-Host 'Package install failed.'; exit 1 }
& $python -m playwright install chromium
if ($LASTEXITCODE -ne 0) { Write-Host 'Browser install failed.'; exit 1 }
& $python verify.py
$result = $LASTEXITCODE
Write-Host 'Full report: VERIFY_RESULTS.txt'
exit $result
