# Runs the API (port 8000) and the web app (port 3000) together. Close the window to stop both.
$root = Join-Path $PSScriptRoot ".."
$api = Start-Process -PassThru -NoNewWindow -WorkingDirectory (Join-Path $root "apps\api") `
  -FilePath ".\.venv\Scripts\uvicorn.exe" -ArgumentList "app.main:app", "--reload", "--port", "8000"
try { Set-Location (Join-Path $root "apps\web"); npm run dev } finally { Stop-Process -Id $api.Id -ErrorAction SilentlyContinue }
