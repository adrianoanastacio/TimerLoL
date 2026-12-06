# TimerLoL

Timer de feitiços sobreposto ao jogo (TOP, JG, MID, ADC, SUP), sincronizado entre dois PCs.

## Instalar e abrir (PowerShell)

```powershell
iwr https://github.com/adrianoanastacio/TimerLoL/archive/refs/heads/main.zip -OutFile $env:TEMP\t.zip; Expand-Archive $env:TEMP\t.zip $HOME\Desktop -Force; cd $HOME\Desktop\TimerLoL-main; pip install paho-mqtt keyboard pillow; start pythonw timer.py
```

Requer Python (python.org, marcar "Add Python to PATH"). Jogo em modo **Sem bordas**.

Na primeira vez ele pede o **código da sala** — use o mesmo nos dois PCs.

## Controles
- Clique esquerdo: inicia/reinicia · clique direito: cancela
- Roda do mouse: haste (0/10/18/20/28/38)
- Ctrl+Shift+1..5: inicia a linha · Ctrl+Shift+Q: fecha
- Arraste pela barrinha do topo para mover

Tempos base em `config.json` (`cooldown`, em segundos).
