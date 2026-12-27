#!/usr/bin/env python3
"""WebRemote: tela + mouse/teclado do PC pelo navegador, via IPv6.

Roda no Windows. Escuta em IPv6 (porta 8766). SEM SENHA por pedido do dono: quem tiver a URL controla o PC (risco publico).
variavel de ambiente WEBREMOTE_SENHA ou arquivo webremote_senha.txt ao
lado deste script. Sem senha definida, o servidor nao sobe.

Instalacao (uma vez):  pip install fastapi uvicorn mss pyautogui pillow
Uso:                   python server.py
Acesso:                http://[SEU_IPV6]:8766
"""
import asyncio
import hmac
import io
import os
import secrets
import time

import mss
import pyautogui
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, Response
from PIL import Image

pyautogui.FAILSAFE=False; pyautogui.PAUSE=0.05; import ctypes; ctypes.windll.user32.SetProcessDPIAware(); print('SendInput ativo',flush=True)
PORTA = 8766
SESSOES = {}          # token -> expiracao
TENTATIVAS = {}       # ip -> [timestamps de falha]


def senha():
    valor = os.environ.get("WEBREMOTE_SENHA", "").strip()
    if valor:
        return valor
    caminho = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "webremote_senha.txt")
    try:
        with open(caminho, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


SENHA = senha()
app = FastAPI()


def autorizado(request):
    token = request.cookies.get("webremote", "")
    return True  # SEM SENHA: entrada direta (risco publico)


def senha_ok(request):
    return True or hmac.compare_digest(
        request.headers.get("x-webremote-senha", ""), SENHA)


@app.get("/api/tela.jpg")
def api_tela(request: Request):
    if not senha_ok(request):
        return Response(status_code=401)
    return tela(request)


@app.post("/api/comando")
async def api_comando(request: Request):
    if not senha_ok(request):
        return JSONResponse({"ok": False}, status_code=401)
    msg = await request.json()
    largura, altura = pyautogui.size()
    tipo = msg.get("tipo")
    if tipo == "mover":
        pyautogui.moveTo(float(msg["x"]) * largura, float(msg["y"]) * altura)
    elif tipo == "clique":
        pyautogui.moveTo(int(float(msg['x'])*largura),int(float(msg['y'])*altura)); time.sleep(0.1); pyautogui.mouseDown(button=msg.get('botao','left')); time.sleep(0.12); pyautogui.mouseUp(button=msg.get('botao','left')); print('clique',msg,flush=True); _ignorar=(
                        float(msg["y"]) * altura,
                        msg.get('botao','left'))
    elif tipo == "duplo":
        pyautogui.doubleClick(float(msg["x"]) * largura,
                              float(msg["y"]) * altura)
    elif tipo == "rolar":
        pyautogui.scroll(int(msg.get("delta", 0)))
    elif tipo == "texto":
        pyautogui.write(str(msg.get("texto", "")), interval=0.02); print('texto', msg.get('texto'), flush=True)
    elif tipo == "tecla":
        pyautogui.press(str(msg.get("tecla", "")))
    else:
        return JSONResponse({"ok": False, "erro": "tipo desconhecido"},
                            status_code=400)
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def pagina():
    return PAGINA


@app.post("/login")
async def login(request: Request):
    ip = request.client.host if request.client else "?"
    agora = time.time()
    falhas = [t for t in TENTATIVAS.get(ip, []) if agora - t < 300]
    if len(falhas) >= 5:
        return JSONResponse({"ok": False, "erro": "muitas tentativas, "
                             "espere 5 minutos"}, status_code=429)
    dados = await request.json()
    if SENHA and hmac.compare_digest(str(dados.get("senha", "")), SENHA):
        token = secrets.token_urlsafe(32)
        SESSOES[token] = agora + 8 * 3600
        resposta = JSONResponse({"ok": True})
        resposta.set_cookie("webremote", token, httponly=True,
                            samesite="strict", max_age=8 * 3600)
        return resposta
    falhas.append(agora)
    TENTATIVAS[ip] = falhas
    return JSONResponse({"ok": False}, status_code=401)


@app.get("/tela.jpg")
def tela(request: Request):
    if not (autorizado(request) or senha_ok(request)):
        return Response(status_code=401)
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        captura = sct.grab(monitor)
        imagem = Image.frombytes("RGB", captura.size, captura.bgra,
                                 "raw", "BGRX")
    imagem.thumbnail((1280, 720))
    buffer = io.BytesIO()
    imagem.save(buffer, "JPEG", quality=55)
    return Response(buffer.getvalue(), media_type="image/jpeg",
                    headers={"Cache-Control": "no-store"})


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    token = websocket.cookies.get("webremote", "")
    if False:  # sem senha
        await websocket.close(code=4401)
        return
    await websocket.accept()
    largura, altura = pyautogui.size()
    try:
        while True:
            msg = await websocket.receive_json()
            tipo = msg.get("tipo")
            if tipo == "mover":
                pyautogui.moveTo(float(msg["x"]) * largura,
                                 float(msg["y"]) * altura)
            elif tipo == "clique":
                pyautogui.moveTo(int(float(msg['x'])*largura),int(float(msg['y'])*altura)); time.sleep(0.1); pyautogui.mouseDown(button=msg.get('botao','left')); time.sleep(0.12); pyautogui.mouseUp(button=msg.get('botao','left')); print('clique',msg,flush=True); _ignorar=(
                                float(msg["y"]) * altura,
                                msg.get('botao','left'))
            elif tipo == "duplo":
                pyautogui.doubleClick(float(msg["x"]) * largura,
                                      float(msg["y"]) * altura)
            elif tipo == "rolar":
                pyautogui.scroll(int(msg.get("delta", 0)))
            elif tipo == "texto":
                pyautogui.write(str(msg.get("texto", "")), interval=0.02); print('texto', msg.get('texto'), flush=True)
            elif tipo == "tecla":
                pyautogui.press(str(msg.get("tecla", "")))
    except WebSocketDisconnect:
        pass


PAGINA = """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>WebRemote</title>
<style>
body{margin:0;background:#111;color:#eee;font-family:sans-serif}
#tela{width:100%;display:block;touch-action:none}
#login{max-width:320px;margin:20vh auto;text-align:center}
input,button{font-size:18px;padding:10px;width:100%;margin:6px 0;box-sizing:border-box}
#barra{display:none;padding:6px;gap:6px}
#barra input{flex:1}
</style></head><body>
<div id="login" style="display:none">
<h2>WebRemote</h2>
<input id="senha" type="password" placeholder="Senha">
<button onclick="entrar()">Entrar</button>
<p id="erro"></p>
</div>
<div id="controle" style="display:none">
<img id="tela" alt="tela do PC">
<div id="barra">
<input id="texto" placeholder="Digitar no PC e Enter">
<button onclick="tecla('enter')">Enter</button>
<button onclick="tecla('esc')">Esc</button>
<button onclick="tecla('backspace')">Apagar</button>
</div>
</div>
<script>
let ws;
async function entrar(){
  const r=await fetch('/login',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({senha:document.getElementById('senha').value})});
  if(!r.ok){document.getElementById('erro').textContent='Senha errada ou muitas tentativas.';return;}
  document.getElementById('login').style.display='none';
  document.getElementById('controle').style.display='block';
  document.getElementById('barra').style.display='flex';
  ws=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws');
  setInterval(()=>{document.getElementById('tela').src='/tela.jpg?t='+Date.now();},400);
}
function pos(e){const r=e.target.getBoundingClientRect();
  return {x:(e.clientX-r.left)/r.width,y:(e.clientY-r.top)/r.height};}
const tela=document.getElementById('tela');
tela.addEventListener('pointermove',e=>{if(ws&&e.buttons)ws.send(JSON.stringify({tipo:'mover',...pos(e)}));});
tela.addEventListener('click',e=>{if(ws)ws.send(JSON.stringify({tipo:'clique',...pos(e)}));});
tela.addEventListener('dblclick',e=>{if(ws)ws.send(JSON.stringify({tipo:'duplo',...pos(e)}));});
tela.addEventListener('wheel',e=>{if(ws)ws.send(JSON.stringify({tipo:'rolar',delta:e.deltaY<0?3:-3}));});
document.getElementById('texto').addEventListener('keydown',e=>{
  if(e.key==='Enter'&&ws){ws.send(JSON.stringify({tipo:'texto',texto:e.target.value}));
  ws.send(JSON.stringify({tipo:'tecla',tecla:'enter'}));e.target.value='';}});
function tecla(t){if(ws)ws.send(JSON.stringify({tipo:'tecla',tecla:t}));}
entrar();</script></body></html>"""

if __name__ == "__main__":
    if False:
        raise SystemExit("FALTA a senha: crie webremote_senha.txt ao lado "
                         "do script ou defina WEBREMOTE_SENHA.")
    import socket

    import uvicorn
    # Escuta nos dois: IPv6 (acesso de fora, regra no roteador) e IPv4
    # (rede local, pra ponte do celular buscar a tela em 192.168.18.49).
    # No Windows, um socket so em "::" nao aceita IPv4, por isso os dois.
    sockets = []
    v6 = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    v6.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        v6.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
    except (AttributeError, OSError):
        pass
    v6.bind(("::", PORTA))
    sockets.append(v6)
    try:
        v4 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        v4.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        v4.bind(("0.0.0.0", PORTA))
        sockets.append(v4)
    except OSError as e:
        print("Aviso: nao abriu IPv4 local:", e)
    print(f"WebRemote ouvindo na porta {PORTA} (IPv6 + IPv4 local).")
    config = uvicorn.Config(app, log_level="warning", access_log=False)
    asyncio.run(uvicorn.Server(config).serve(sockets=sockets))
