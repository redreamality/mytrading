$Host.UI.RawUI.WindowTitle = "mytrading web"
Set-Location $PSScriptRoot

Start-Process powershell -ArgumentList "-Command", "uv run uvicorn web.backend.main:create_app --factory --host 127.0.0.1 --port 18066" -WorkingDirectory $PSScriptRoot
Start-Process powershell -ArgumentList "-Command", "cd web/frontend; pnpm dev --port 54321" -WorkingDirectory $PSScriptRoot

Write-Host "backend  http://127.0.0.1:18066"
Write-Host "frontend http://localhost:54321"
