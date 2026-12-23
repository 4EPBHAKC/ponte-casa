#!/usr/bin/env python3
"""Ponte Telegram -> PC (Wake on LAN) + TV Google/Android TV (ADB de rede).

Roda num Android parado (Termux) no Wi-Fi de casa. O Telegram so entrega a
mensagem; quem executa na rede local e este programa.

Preencha no aparelho (nunca no chat), num arquivo ~/.ponte.env
(chmod 600), uma linha por item: BOT_TOKEN=..., ALLOWED_USER_ID=...,
TV_IP=... (TV so depois). TV_MAC e opcional, mas ajuda a acordar a TV
do standby via Wake on LAN, se a TV tiver essa opcao ligada nas
configuracoes de rede/energia. Variavel de ambiente tambem funciona e
tem prioridade sobre o arquivo.

No Termux, uma vez:  pkg install python android-tools

Comandos no bot:
  /meu_id          mostra o seu ID numerico (pra preencher o .ponte.env)
  /ping            confirma que a ponte esta viva e voce autorizado
  /wake            acorda o PC
  /status          testa se o PC responde
  /tv_liga         acorda a TV (WoL, se houver MAC) + tecla WAKEUP via ADB
  /tv_desliga      tecla SLEEP via ADB
  /tv_volume_mais  /tv_volume_menos  /tv_mudo
  /tv_home  /tv_voltar  /tv_ok  /tv_cima  /tv_baixo  /tv_esquerda  /tv_direita
  /tv_status       testa se a TV responde na rede
  /dispositivos    lista quem responde na mesma rede Wi-Fi da ponte
"""
import concurrent.futures
import ipaddress
import json
import os
import shutil
import socket
import subprocess
import time
import urllib.request

def _load_env_file(path="~/.ponte.env"):
    """Le KEY=VALUE de ~/.ponte.env sem sobrescrever o ambiente."""
    try:
        with open(os.path.expanduser(path), encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(),
                                      value.strip().strip('"').strip("'"))
    except OSError:
        pass


_load_env_file()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "COLE_O_TOKEN_AQUI")
try:
    ALLOWED_USER_ID = int(os.environ.get("ALLOWED_USER_ID", "0"))
except ValueError:
    ALLOWED_USER_ID = 0
PC_MAC = "00:E0:4C:DB:03:08"
PC_IP = "192.168.18.49"
try:
    COMMAND_CHANNEL_ID = int(os.environ.get("COMMAND_CHANNEL_ID", "0"))
except ValueError:
    COMMAND_CHANNEL_ID = 0
PONTE_SEGREDO = os.environ.get("PONTE_SEGREDO", "")
WEBREMOTE_SENHA = os.environ.get("WEBREMOTE_SENHA", "")  # mesma senha do webremote_senha.txt do PC, so no ~/.ponte.env
TV_IP = os.environ.get("TV_IP", "")      # ex.: 192.168.18.60
TV_MAC = os.environ.get("TV_MAC", "")    # ex.: AA:BB:CC:DD:EE:FF (opcional)
BROADCAST = "192.168.18.255"
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

# Codigos de tecla do Android (adb shell input keyevent <codigo>)
TV_KEYS = {
    "/tv_liga": 224,         # WAKEUP
    "/tv_desliga": 223,      # SLEEP
    "/tv_volume_mais": 24,   # VOLUME_UP
    "/tv_volume_menos": 25,  # VOLUME_DOWN
    "/tv_mudo": 164,         # VOLUME_MUTE
    "/tv_home": 3,           # HOME
    "/tv_voltar": 4,         # BACK
    "/tv_ok": 23,            # DPAD_CENTER
    "/tv_cima": 19,
    "/tv_baixo": 20,
    "/tv_esquerda": 21,
    "/tv_direita": 22,
}


def api(method, **params):
    data = json.dumps(params).encode()
    req = urllib.request.Request(f"{API}/{method}", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=35) as resp:
        return json.load(resp)


def send(chat_id, text):
    try:
        api("sendMessage", chat_id=chat_id, text=text)
    except Exception as e:
        print("sendMessage falhou:", e)


def wake(mac_text, ip=""):
    mac = bytes.fromhex(mac_text.replace(":", "").replace("-", ""))
    packet = b"\xff" * 6 + mac * 16
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    for _ in range(3):
        sock.sendto(packet, (BROADCAST, 9))
        if ip:
            sock.sendto(packet, (ip, 9))
        time.sleep(0.3)
    sock.close()


def online(ip):
    if not ip:
        return False
    r = subprocess.run(["ping", "-c", "1", "-W", "2", ip],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r.returncode == 0


KNOWN_DEVICES = {
    "192.168.18.1": "roteador principal (Huawei)",
    "192.168.18.9": "segundo roteador",
    "192.168.18.49": "PC do Senhor",
    "192.168.18.55": "camera da garagem",
    "192.168.100.1": "segundo roteador (rede dele)",
}


def local_ip():
    """IP da ponte na rede de casa (pra saber qual faixa varrer)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.168.18.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return ""
    finally:
        sock.close()


def arp_table():
    """IP -> MAC a partir da tabela ARP (pode vir vazia em Android novo)."""
    table = {}
    try:
        with open("/proc/net/arp", encoding="utf-8") as fh:
            next(fh, None)  # cabecalho
            for line in fh:
                parts = line.split()
                if len(parts) >= 6 and parts[2] == "0x2":
                    table[parts[0]] = parts[3].upper()
    except OSError:
        pass
    return table


def list_devices():
    """Varre a faixa /24 da ponte e lista quem responde ao ping.

    So enxerga a rede em que a ponte esta: se ela estiver no Wi-Fi do
    roteador principal (192.168.18.x), nao ve os aparelhos atras do
    segundo roteador (192.168.100.x), e vice-versa. Celulares podem
    aparecer com MAC aleatorio, entao nem sempre da pra identificar
    o dono so pelo MAC.
    """
    bridge_ip = local_ip()
    if not bridge_ip:
        return ("Nao consegui descobrir o IP da ponte. Confira se o "
                "celular esta no Wi-Fi principal 192.168.18.x.")
    network = ipaddress.ip_network(f"{bridge_ip}/24", strict=False)
    hosts = [str(ip) for ip in network.hosts()]

    def probe(ip):
        return ip if online(ip) else None

    with concurrent.futures.ThreadPoolExecutor(max_workers=32) as pool:
        found = [ip for ip in pool.map(probe, hosts) if ip]
    if bridge_ip not in found:
        found.append(bridge_ip)
    found.sort(key=lambda ip: int(ipaddress.ip_address(ip)))

    macs = arp_table()
    lines = [f"Dispositivos respondendo em {network} "
             f"(ponte em {bridge_ip}): {len(found)}"]
    for ip in found:
        label = KNOWN_DEVICES.get(ip, "")
        if TV_IP and ip == TV_IP:
            label = "TV Google"
        if ip == bridge_ip:
            label = (label + " / " if label else "") + "esta ponte"
        mac = macs.get(ip, "")
        lines.append(f"- {ip}" + (f" ({label})" if label else "")
                     + (f" MAC {mac}" if mac else ""))
    return "\n".join(lines)


def tv_key(code):
    """Manda uma tecla pra TV via ADB de rede. Retorna (ok, detalhe)."""
    if not TV_IP:
        return False, "TV_IP nao preenchido na ponte."
    if not shutil.which("adb"):
        return False, "adb nao instalado no Termux (pkg install android-tools)."
    target = f"{TV_IP}:5555"
    # connect e idempotente; na primeira vez a TV mostra um pedido de
    # autorizacao na tela, que precisa ser aceito com o controle.
    subprocess.run(["adb", "connect", target],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=10)
    r = subprocess.run(["adb", "-s", target, "shell", "input", "keyevent",
                        str(code)],
                       capture_output=True, text=True, timeout=10)
    if r.returncode == 0:
        return True, ""
    return False, (r.stderr or r.stdout or "adb falhou").strip()[:200]


def handle_tv(chat_id, text):
    cmd = text.split()[0]
    if cmd == "/tv_status":
        send(chat_id, "TV respondendo na rede." if online(TV_IP)
             else "TV nao respondeu (standby profundo ou IP errado).")
        return
    if cmd == "/tv_liga" and TV_MAC:
        wake(TV_MAC, TV_IP)
        time.sleep(2)
    ok, detail = tv_key(TV_KEYS[cmd])
    if ok:
        send(chat_id, f"Comando {cmd} enviado pra TV.")
    elif cmd == "/tv_liga" and TV_MAC:
        send(chat_id, "Pacote de acordar enviado pra TV, mas o ADB nao "
                      f"respondeu ainda: {detail}")
    else:
        send(chat_id, f"Nao consegui comandar a TV: {detail}")



WEBREMOTE = f"http://{PC_IP}:8766"


def webremote_comando(payload):
    """Manda clique/tecla/texto pro WebRemote do PC pela rede local."""
    if not WEBREMOTE_SENHA:
        return False, "WEBREMOTE_SENHA nao preenchido na ponte."
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{WEBREMOTE}/api/comando", data=data,
        headers={"Content-Type": "application/json",
                 "x-webremote-senha": WEBREMOTE_SENHA})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200, ""
    except Exception as e:
        return False, str(e)


def send_tela(chat_id):
    """Busca a foto da tela no WebRemote e manda como foto no Telegram."""
    if not WEBREMOTE_SENHA:
        send(chat_id, "WEBREMOTE_SENHA nao preenchido na ponte.")
        return
    req = urllib.request.Request(
        f"{WEBREMOTE}/api/tela.jpg",
        headers={"x-webremote-senha": WEBREMOTE_SENHA})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            jpeg = resp.read()
    except Exception as e:
        send(chat_id, f"Nao consegui pegar a tela do PC: {e}")
        return
    boundary = "----ponte" + str(int(time.time()))
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="chat_id"\r\n\r\n'
        f"{chat_id}\r\n"
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="photo"; '
        f'filename="tela.jpg"\r\n'
        f"Content-Type: image/jpeg\r\n\r\n"
    ).encode() + jpeg + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"{API}/sendPhoto", data=body,
        headers={"Content-Type":
                 f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            json.load(resp)
    except Exception as e:
        send(chat_id, f"Tela capturada, mas o envio falhou: {e}")


def handle_webremote(chat_id, text, raw_text):
    parts = text.split()
    cmd = parts[0]
    if cmd == "/tela":
        send_tela(chat_id)
        return
    if cmd in ("/clique", "/duplo"):
        try:
            x, y = float(parts[1].replace(",", ".")), float(parts[2].replace(",", "."))
            assert 0 <= x <= 1 and 0 <= y <= 1
        except (IndexError, ValueError, AssertionError):
            send(chat_id, f"Uso: {cmd} X Y com X e Y de 0 a 1. "
                          f"Ex.: {cmd} 0.5 0.5")
            return
        ok, detail = webremote_comando(
            {"tipo": "clique" if cmd == "/clique" else "duplo",
             "x": x, "y": y})
    elif cmd == "/texto":
        texto = raw_text[len("/texto"):].strip()
        if not texto:
            send(chat_id, "Uso: /texto <o que digitar no PC>")
            return
        ok, detail = webremote_comando({"tipo": "texto", "texto": texto})
    elif cmd == "/tecla":
        if len(parts) < 2:
            send(chat_id, "Uso: /tecla enter (ou esc, backspace, tab...)")
            return
        ok, detail = webremote_comando({"tipo": "tecla", "tecla": parts[1]})
    elif cmd == "/rolar":
        try:
            delta = int(parts[1])
        except (IndexError, ValueError):
            send(chat_id, "Uso: /rolar 3 (positivo sobe, negativo desce)")
            return
        ok, detail = webremote_comando({"tipo": "rolar", "delta": delta})
    else:
        return
    send(chat_id, f"Comando {cmd} executado no PC." if ok
         else f"Nao consegui executar {cmd} no PC: {detail}")



def main():
    if not BOT_TOKEN or BOT_TOKEN == "COLE_O_TOKEN_AQUI":
        print("FALTA o BOT_TOKEN: preencha ~/.ponte.env no aparelho "
              "(BOT_TOKEN=... e ALLOWED_USER_ID=...) e rode de novo.")
        return
    bridge_ip = local_ip()
    print(f"Ponte ligada em {bridge_ip}. Esperando comandos...")
    if not bridge_ip.startswith("192.168.18."):
        print("AVISO: a ponte nao esta na rede principal 192.168.18.x. "
              "Conecte o celular no Wi-Fi principal (nao no segundo "
              "roteador 192.168.100.x), senao /wake pode nao alcancar o PC.")
    if not ALLOWED_USER_ID:
        print("AVISO: ALLOWED_USER_ID nao preenchido. Mande /meu_id pro "
              "bot, copie o numero pro ~/.ponte.env e reinicie a ponte.")
    if not shutil.which("ping"):
        print("AVISO: comando ping nao encontrado; /status e "
              "/dispositivos nao vao funcionar neste aparelho.")
    offset = None
    while True:
        try:
            params = {"timeout": 30}
            if offset is not None:
                params["offset"] = offset
            updates = api("getUpdates", **params).get("result", [])
            for upd in updates:
                offset = upd["update_id"] + 1
                msg = upd.get("message") or {}
                channel_msg = upd.get("channel_post") or {}
                if channel_msg:
                    # Comando vindo do canal privado de comandos (Dark
                    # posta la com o token guardado no cofre). So aceita
                    # o canal configurado em COMMAND_CHANNEL_ID.
                    channel_id = (channel_msg.get("chat") or {}).get("id")
                    raw_text = (channel_msg.get("text") or "").strip()
                    text = raw_text.lower()
                    if text.startswith("/canal_id"):
                        send(channel_id, f"ID deste canal: {channel_id}. "
                                         "Preencha COMMAND_CHANNEL_ID com "
                                         "ele no ~/.ponte.env e reinicie.")
                        continue
                    if not COMMAND_CHANNEL_ID or channel_id != COMMAND_CHANNEL_ID:
                        print("Post ignorado de canal nao autorizado:",
                              channel_id)
                        continue
                    # Responde no canal e executa como comando autorizado.
                    msg = channel_msg
                    user_id = ALLOWED_USER_ID
                    chat_id = channel_id
                else:
                    user_id = (msg.get("from") or {}).get("id")
                    chat_id = (msg.get("chat") or {}).get("id")
                    raw_text = (msg.get("text") or "").strip()
                    text = raw_text.lower()
                if text.startswith("/meu_id"):
                    # So devolve o ID de quem mandou; nao executa nada.
                    send(chat_id, f"Seu ID numerico e {user_id}. "
                                  "Preencha ALLOWED_USER_ID com ele no "
                                  "~/.ponte.env do celular parado e "
                                  "reinicie a ponte.")
                    continue
                if user_id != ALLOWED_USER_ID:
                    print("Comando ignorado de usuario nao autorizado:", user_id)
                    continue
                if text.startswith("/ping"):
                    send(chat_id, f"Ponte viva em {local_ip()} "
                                  f"(PC {PC_IP}).")
                elif text.startswith("/wake"):
                    wake(PC_MAC, PC_IP)
                    send(chat_id, "Pacote magico enviado. Verificando por "
                                  "ping se o PC acordou...")
                    acordou = False
                    for _ in range(18):
                        time.sleep(5)
                        if online(PC_IP):
                            acordou = True
                            break
                    send(chat_id, "PC acordou e respondeu ao ping."
                         if acordou else
                         "PC nao respondeu ao ping em 90s (pode ter ligado "
                         "sem entrar na rede, ou nao acordou).")
                elif text.split() and text.split()[0] in (
                        "/desliga", "/cancela_desliga", "/suspende",
                        "/exec", "/abre", "/menu", "/pasta", "/arquivos",
                        "/programas", "/volume", "/bloqueia", "/reinicia",
                        "/agy"):
                    # Atalhos viram /exec ou /abre no agente do PC.
                    atalhos = {
                        "/menu": '/exec powershell -c "(New-Object '
                                 '-ComObject Shell.Application).'
                                 'ToggleDesktop()"',
                        "/programas": "/exec tasklist",
                        "/bloqueia": "/exec rundll32.exe user32.dll,"
                                     "LockWorkStation",
                        "/reinicia": "/exec shutdown /r /t 10",
                    }
                    if text.startswith("/agy"):
                        pergunta = text[4:].strip().replace('"', "'")
                        ordem = ('/exec "C:\\Users\\PC\\AppData\\Local\\agy'
                                 f'\\bin\\agy.exe" -p "{pergunta}"')
                    elif text.startswith("/pasta "):
                        nome = text[7:].strip()
                        ordem = (f'/exec mkdir "%USERPROFILE%\\Desktop\\'
                                 f'{nome}"')
                    elif text.startswith("/arquivos"):
                        ordem = '/exec dir "%USERPROFILE%\\Desktop"'
                    elif text.split()[0] in atalhos:
                        ordem = atalhos[text.split()[0]]
                    else:
                        ordem = text
                    if not PONTE_SEGREDO:
                        send(chat_id, "PONTE_SEGREDO nao preenchido na ponte.")
                    else:
                        try:
                            with socket.create_connection((PC_IP, 8765),
                                                          timeout=70) as conn:
                                conn.sendall(f"{PONTE_SEGREDO} "
                                             f"{ordem}".encode())
                                resposta = conn.recv(4096).decode(
                                    "utf-8", "replace")
                            send(chat_id, f"PC respondeu: {resposta}")
                        except OSError as e:
                            send(chat_id, "Agente do PC nao respondeu "
                                          f"(PC desligado ou agente parado): {e}")
                elif text.startswith("/status"):
                    send(chat_id, "PC ligado e respondendo." if online(PC_IP)
                         else "PC nao respondeu (desligado ou ainda ligando).")
                elif text.startswith("/verifica"):
                    alvos = dict(KNOWN_DEVICES)
                    alvos[local_ip()] = "esta ponte"
                    if TV_IP:
                        alvos[TV_IP] = "TV Google"
                    linhas = ["Verificacao por ping:"]
                    for ip, nome in sorted(alvos.items()):
                        if not ip:
                            continue
                        linhas.append(f"- {nome} ({ip}): "
                                      + ("respondeu" if online(ip)
                                         else "sem resposta"))
                    send(chat_id, "\n".join(linhas))
                elif text.startswith("/dispositivos") or text.startswith("/rede"):
                    send(chat_id, "Varrendo a rede, um instante...")
                    send(chat_id, list_devices())
                elif text.split() and text.split()[0] in (
                        "/tela", "/clique", "/duplo", "/texto",
                        "/tecla", "/rolar"):
                    handle_webremote(chat_id, text, raw_text)
                elif (text.split() and text.split()[0] in TV_KEYS) \
                        or text.startswith("/tv_status"):
                    handle_tv(chat_id, text)
                elif text.startswith("/start") or text.startswith("/help"):
                    send(chat_id, "PC: /wake /status | TV: /tv_liga /tv_desliga "
                                  "/tv_volume_mais /tv_volume_menos /tv_mudo "
                                  "/tv_home /tv_voltar /tv_ok /tv_status | "
                                  "Rede: /dispositivos")
        except Exception as e:
            print("Erro, tentando de novo em 5s:", e)
            time.sleep(5)


if __name__ == "__main__":
    main()
