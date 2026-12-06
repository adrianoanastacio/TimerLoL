# Instalador do TimerLoL: baixa, instala dependências e cria atalho na Área de Trabalho
$desk = [Environment]::GetFolderPath("Desktop")
$zip  = "$env:TEMP\timerlol.zip"
Write-Host "Baixando TimerLoL..."
Invoke-WebRequest "https://github.com/adrianoanastacio/TimerLoL/archive/refs/heads/main.zip" -OutFile $zip -UseBasicParsing
Expand-Archive $zip $desk -Force
$dir = "$desk\TimerLoL-main"
Write-Host "Instalando dependencias..."
python -m pip install --quiet paho-mqtt keyboard pillow
$s = (New-Object -ComObject WScript.Shell).CreateShortcut("$desk\TimerLoL.lnk")
$s.TargetPath = "powershell.exe"
$s.Arguments = "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$dir\abrir.ps1`""
$s.WorkingDirectory = $dir
$s.IconLocation = "shell32.dll,265"
$s.Save()
Write-Host "Pronto! Use o atalho 'TimerLoL' na Area de Trabalho."
Start-Process pythonw "$dir\timer.py" -WorkingDirectory $dir
