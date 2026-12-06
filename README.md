# TimerLoL

Timer de feitiços sobreposto ao jogo (TOP, JG, MID, ADC, SUP), sincronizado entre dois PCs.

## Instalar e abrir (PowerShell)

```powershell
iwr https://github.com/adrianoanastacio/TimerLoL/archive/refs/heads/main.zip -OutFile $env:TEMP\t.zip; Expand-Archive $env:TEMP\t.zip $HOME\Desktop -Force; cd $HOME\Desktop\TimerLoL-main; pip install paho-mqtt keyboard pillow; start pythonw timer.py
```

Requer Python (python.org, marcar "Add Python to PATH"). Jogo em modo **Sem bordas**.

Na primeira vez ele pede o **código da sala** — use o mesmo nos dois PCs.

## Minichat (caixa embaixo dos timers)
Ctrl+Shift+Enter foca o chat. Comandos (valem nos dois PCs):

| comando | efeito |
|---|---|
| `adc cdbota` | bota (haste 10) |
| `mid cdruna` | runa (haste 18) |
| `top cdrunabota` | runa + bota (haste 28) |
| `jg cdbase` | sem haste |
| `sup 420` | muda o tempo base |
| `adc` | inicia o timer |
| `adc x` | cancela |
| `todos cdbase` | aplica em todos |
| `adc jinx` | troca o ícone pelo campeão (qualquer nome, ex. `mid ahri`, `top mundo`, `jg lee`) |
| `adc limpar` | volta pro texto da lane |
| `nick Adriano` | define seu apelido no chat |
| qualquer outra frase | vira mensagem no chat compartilhado |
| `tetris` | abre um Tetris 1v1 nos dois PCs |
| `ajuda` | mostra os comandos |

## Controles
- Clique esquerdo: inicia/reinicia · clique direito: cancela
- Roda do mouse: haste (0/10/18/20/28/38)
- Ctrl+Shift+1..5: inicia a linha · Ctrl+Shift+Q: fecha
- Arraste pela barrinha do topo para mover

Tempos base em `config.json` (`cooldown`, em segundos).
