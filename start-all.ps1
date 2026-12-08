# Starts every Orvello service in its own window. MySQL (XAMPP/Laragon) must already be running.
# Run from PowerShell:  powershell -ExecutionPolicy Bypass -File .\start-all.ps1
$root = $PSScriptRoot

function Start-Service-Window($title, $dir, $command) {
    Start-Process powershell -ArgumentList '-NoExit', '-Command',
        "`$Host.UI.RawUI.WindowTitle = '$title'; Set-Location '$root\$dir'; $command"
}

Start-Service-Window 'Orvello backend :8000' 'backend' '.\dev\serve.ps1'
Start-Service-Window 'Orvello voice :8001' 'voice' '.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001'
Start-Service-Window 'Orvello website :3000' 'orvello' 'npm.cmd run dev'
if ((Get-Content "$root\backend\.env" -Raw) -match '(?m)^WHATSAPP_DRIVER=greenapi') {
    Start-Service-Window 'Orvello WhatsApp worker' 'backend' 'php artisan whatsapp:run'
}

Write-Host 'Started. Store: http://localhost:3000   Dashboard: http://localhost:3000/dashboard'
