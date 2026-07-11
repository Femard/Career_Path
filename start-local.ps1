# Lance Career Path en local (Windows)
# Backend : http://localhost:8010  |  Frontend : http://localhost:3000
# (port 8010 car 8000 est occupé par une autre application sur ce PC)

$root = $PSScriptRoot

Start-Process powershell -ArgumentList @(
    '-NoExit', '-Command',
    "cd '$root\backend'; ./venv/Scripts/python -m uvicorn app.main:app --port 8010"
) -WindowStyle Minimized

Start-Process powershell -ArgumentList @(
    '-NoExit', '-Command',
    "cd '$root\frontend'; `$env:NEXT_PUBLIC_API_URL='http://localhost:8010'; npx next dev -p 3000"
) -WindowStyle Minimized

Start-Sleep -Seconds 6
Start-Process "http://localhost:3000"
Write-Host "Career Path démarré — http://localhost:3000 (fermez les deux fenêtres PowerShell pour arrêter)"
