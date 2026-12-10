# TimerLoL

Timer de feitiços sobreposto ao jogo (TOP, JG, MID, ADC, SUP), sincronizado entre dois PCs.

## Instalar (PowerShell, uma vez só)

```powershell
irm https://raw.githubusercontent.com/adrianoanastacio/TimerLoL/main/install.ps1 | iex
```

Isso cria o atalho **TimerLoL** na Área de Trabalho. Depois é só dar dois cliques nele — ele já baixa a versão mais nova e abre.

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
| `adc -10` | tira 10s do timer (marcou atrasado). Se não estiver rodando, inicia já descontando |
| `adc +5` | adiciona 5s ao timer |
| `adc x` | cancela |
| `todos cdbase` | aplica em todos |
| `adc jinx` | troca o ícone pelo campeão (qualquer nome, ex. `mid ahri`, `top mundo`, `jg lee`) |
| `adc limpar` | volta pro texto da lane |
| `nick Adriano` | define seu apelido no chat |
| qualquer outra frase | vira mensagem no chat compartilhado |
| `elo Nome#TAG` | mostra o elo (Solo/Duo e Flex) no chat |
| `partida` | inicia o relógio da partida em 00:00 (ou clique no ⏱) |
| `partida 12:34` | acerta o relógio para 12:34 |
| `partida +5` / `partida -5` | ajusta o relógio em segundos (roda do mouse no ⏱ também) |
| `partida x` | para o relógio (clique direito no ⏱ também) |
| `tamanho 150` | muda o tamanho da janela (60 a 250%) — ou arraste o ◢ no canto |
| `tanques` | abre um jogo de tanques 1v1 estilo Combat |
| `pong` | abre um Pong 1v1 (quem digita fica na esquerda) |
| `tetris` | abre um Tetris 1v1 nos dois PCs |
| `ajuda` | mostra os comandos |

## Relógio da partida
Com o relógio rodando, cada timer marcado mostra ao lado o minuto em que o feitiço volta
(ex.: `ADC flash 14:32`). Ele já vai copiado ao marcar — é só dar **Ctrl+V** no chat do jogo.
Clique no texto amarelo (ou Ctrl+Alt+1..5) para copiar de novo.

## Controles
- Clique esquerdo: inicia/reinicia · clique direito: cancela
- Roda do mouse: haste (0/10/18/20/28/38)
- Ctrl+Shift+1..5: inicia a linha · Ctrl+Shift+Q: fecha
- Arraste pela barrinha do topo para mover

Tempos base em `config.json` (`cooldown`, em segundos).

## Chave da Riot (para o comando `elo`)
1. Entre em https://developer.riotgames.com com sua conta do LoL.
2. Copie a **Development API Key** (vale 24h) — ou peça uma **Personal API Key**, que não vence.
3. Crie o arquivo `apikey.txt` dentro da pasta `TimerLoL-main` e cole a chave nele.

Nunca suba essa chave pro GitHub (o `apikey.txt` já está no .gitignore).
