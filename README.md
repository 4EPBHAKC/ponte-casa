# Ponte pra TV com Google — o que falta

Senhor, a TV ter Google muda o plano pra melhor: nada de infravermelho.
A ponte no celular parado comanda a TV pela rede Wi-Fi (ADB de rede),
do mesmo jeito que acorda o PC. O programa já está estendido em
`ponte_telegram_tv.py`, com comandos `/tv_liga`, `/tv_desliga`,
`/tv_volume_mais`, `/tv_volume_menos`, `/tv_mudo`, `/tv_home`,
`/tv_voltar`, `/tv_ok` e `/tv_status`.

Ainda não foi testado na sua TV — isso a gente prova junto. Faltam
marca/modelo e três coisas na própria TV:

## 1. IP (e, se der, o MAC) da TV
Configurações → Rede e internet → sua rede Wi-Fi (ou Sobre → Status).
Anote o endereço IP, tipo `192.168.18.xx`. Se aparecer o endereço MAC,
anote também: ele ajuda a acordar a TV do standby.

## 2. Ligar a depuração
1. Configurações → Sobre → clique 7 vezes em "Compilação" até virar desenvolvedor.
2. Configurações → Preferências do dispositivo → Opções do desenvolvedor.
3. Ligue "Depuração USB" (em algumas TVs aparece também "Depuração de rede").

Os nomes mudam um pouco por marca — por isso a marca/modelo ajuda a
confirmar o caminho exato. Na primeira conexão, a TV mostra um pedido
de autorização na tela: aceite com o controle (e marque "sempre permitir",
se aparecer).

## 3. Acordar do standby
Procure nas configurações de rede/energia algo como "Ligar pela rede",
"Wake on LAN", "Início rápido" ou "Standby de rede" e deixe ligado.
Sem isso, algumas TVs desligam o Wi-Fi no standby e só acordam pelo
controle — nesse caso, o infravermelho volta a ser o plano B pra ligar,
e a rede comanda o resto depois de ligada.

## Na ponte (celular parado, Termux)
```
pkg install python android-tools
```
Preencha `TV_IP` (e `TV_MAC`, se tiver) no programa, junto do token do
bot e do seu ID — tudo digitado no aparelho, nunca no chat.

## Pra eu fechar isso com o Senhor
Me passe marca e modelo da TV e o IP dela. Com isso eu confirmo os
nomes exatos dos menus, preencho o que der e a gente testa `/tv_liga`
e `/tv_volume_mais` na hora.
