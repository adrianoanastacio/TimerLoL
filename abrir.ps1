# Atualiza (se tiver internet) e abre o TimerLoL
$desk = [Environment]::GetFolderPath("Desktop")
$zip  = "$env:TEMP\timerlol.zip"
try {
    Invoke-WebRequest "https://github.com/adrianoanastacio/TimerLoL/archive/refs/heads/main.zip" -OutFile $zip -UseBasicParsing
    Expand-Archive $zip $desk -Force
} catch {}
Set-Location "$desk\TimerLoL-main"
Start-Process pythonw "timer.py"
