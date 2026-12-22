# Ponte no celular parado — roteiro exato de hoje à noite (22/12/2026)

Objetivo de hoje, nesta ordem e sem pular etapa: provar a ponte no PC.
TV fica para depois que o PC passar. Token e ID só no aparelho, nunca no chat.

## Etapa 1 — preparar o celular parado
1. Celular no carregador, conectado no **Wi-Fi principal** (rede 192.168.18.x — não o segundo roteador 192.168.100.x).
2. Instalar o **Termux** (de preferência pelo F-Droid; a versão da Play Store é antiga).
3. Tirar o Termux da economia de bateria: Configurações → Apps → Termux → Bateria → **Sem restrições** (o nome muda por marca).
4. No Termux:
   ```
   pkg update
   pkg install python android-tools
   termux-wake-lock
   ```
   Critério de sucesso: os comandos terminam sem erro. Se `termux-wake-lock` não existir, trave a tela ligada nas configurações e siga — não é impeditivo pro teste.

## Etapa 2 — criar o bot e preencher os dados no aparelho
1. No Telegram do celular principal, falar com **@BotFather** → `/newbot` → nome e username terminando em `bot`. Ele devolve o token.
2. Baixar no celular parado o arquivo `ponte_telegram_tv.py` (versão revisada de hoje, com `/meu_id` e `/ping`) e deixar na pasta inicial do Termux (`~/`).
3. No Termux, criar o arquivo de dados (só no aparelho):
   ```
   nano ~/.ponte.env
   ```
   Conteúdo, trocando pelo token real:
   ```
   BOT_TOKEN=cole_o_token_aqui
   ALLOWED_USER_ID=0
   ```
   Salvar (Ctrl+O, Enter, Ctrl+X) e proteger:
   ```
   chmod 600 ~/.ponte.env
   ```
4. Rodar a ponte:
   ```
   python ~/ponte_telegram_tv.py
   ```
   Critério de sucesso: aparece `Ponte ligada em 192.168.18.xx`. Se aparecer `AVISO: a ponte nao esta na rede principal`, parar e trocar o Wi-Fi antes de continuar. Se aparecer `FALTA o BOT_TOKEN`, o `.ponte.env` não foi salvo no lugar certo.

## Etapa 3 — autorizar só o Senhor
1. No Telegram, abrir o bot criado e mandar `/meu_id`. Ele responde o ID numérico.
2. Parar a ponte (Ctrl+C), editar `~/.ponte.env` trocando `ALLOWED_USER_ID=0` pelo número recebido, e rodar de novo.
3. Mandar `/ping`. Critério de sucesso: responde `Ponte viva em 192.168.18.xx (PC 192.168.18.49)`.
   Se não responder, o ID ainda está errado ou a ponte não está rodando — não avançar.

## Etapa 4 — provar no PC
1. Com o PC ligado, mandar `/status`. Esperado: `PC ligado e respondendo.`
2. Desligar o PC (desligar mesmo, não só suspender — o WoL em S5 já foi testado localmente em 21/12).
3. No celular principal, **desligar o Wi-Fi** (ficar só nos dados móveis) e mandar `/wake` pro bot.
   Critério de sucesso: o PC liga. Isso prova a ponte de fora de casa, apesar do CGNAT.
4. Só depois: `/dispositivos` pra listar quem responde na rede principal.

## Se algo falhar
- Anotar a mensagem exata da tela do Termux (sem o token) e me mandar. Não tentar outro caminho (ESP32, IPv6, abrir porta) antes de ver o erro — um caminho por vez.
- TV com Google entra só depois do PC provado: aí faltam marca/modelo, IP da TV e depuração de rede (guia em `README-tv-google.md`).
