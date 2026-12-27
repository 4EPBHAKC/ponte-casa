#!/usr/bin/env python3
# WebRemote limpo, SEM SENHA (risco publico: quem tiver a URL controla o PC).
# pip install fastapi uvicorn mss pyautogui pillow
# Uso: python server.py  -> porta 8766 IPv4+IPv6
import asyncio, ctypes, io, time
import mss, pyautogui
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, Response
from PIL import Image

ctypes.windll.user32.SetProcessDPIAware()
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.05
app = FastAPI()
print('WebRemote novo sem senha, SendInput ativo', flush=True)

HTML = '''<!doctype html><html lang=pt-BR><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>WebRemote</title><style>body{margin:0;background:#111;color:#eee;font-family:sans-serif}
#tela{width:100vw;display:block;cursor:pointer}#barra{display:flex;gap:6px;padding:6px}
#txt{flex:1;padding:10px;font-size:16px}button{padding:10px 14px}</style></head><body>
<img id=tela alt="tela do PC">
<div id=barra><input id=txt placeholder="Digitar no PC e Enter">
<button onclick="tecla('enter')">Enter</button><button onclick="tecla('esc')">Esc</button>
<button onclick="tecla('backspace')">Apagar</button></div>
<script>
let ws;function conectar(){ws=new WebSocket((location.protocol=='https:'?'wss://':'ws://')+location.host+'/ws');
ws.onclose=()=>setTimeout(conectar,1000)}conectar();
function enviar(o){if(ws&&ws.readyState==1)ws.send(JSON.stringify(o))}
let img=document.getElementById('tela');
setInterval(()=>{img.src='/tela.jpg?t='+Date.now()},700);
img.onclick=e=>{let r=img.getBoundingClientRect();
enviar({tipo:'clique',x:(e.clientX-r.left)/r.width,y:(e.clientY-r.top)/r.height,botao:'left'})};
img.oncontextmenu=e=>{e.preventDefault();let r=img.getBoundingClientRect();
enviar({tipo:'clique',x:(e.clientX-r.left)/r.width,y:(e.clientY-r.top)/r.height,botao:'right'})};
let txt=document.getElementById('txt');
txt.onkeydown=e=>{if(e.key=='Enter'){enviar({tipo:'texto',texto:txt.value});
enviar({tipo:'tecla',tecla:'enter'});txt.value=''}};
function tecla(t){enviar({tipo:'tecla',tecla:t})}
document.onkeydown=e=>{if(document.activeElement!=txt&&e.key.length==1)enviar({tipo:'texto',texto:e.key})};
</script></body></html>'''

def executar(msg):
    largura, altura = pyautogui.size()
    tipo = msg.get('tipo')
    print('comando', msg, flush=True)
    if tipo == 'clique':
        x = int(float(msg['x']) * largura); y = int(float(msg['y']) * altura)
        botao = msg.get('botao', 'left')
        pyautogui.moveTo(x, y); time.sleep(0.1)
        u=ctypes.windll.user32; u.SetCursorPos(x,y); time.sleep(0.15); d,u_=(0x0008,0x0010) if botao=='right' else (0x0002,0x0004); u.mouse_event(d,0,0,0,0); time.sleep(0.15); u.mouse_event(u_,0,0,0,0); print('clique feito',x,y,botao,flush=True)
    elif tipo == 'mover':
        pyautogui.moveTo(int(float(msg['x'])*largura), int(float(msg['y'])*altura))
    elif tipo == 'texto':
        pyautogui.typewrite(str(msg.get('texto','')), interval=0.03)
    elif tipo == 'tecla':
        pyautogui.press(str(msg.get('tecla','enter')))
    elif tipo == 'rolar':
        pyautogui.scroll(int(msg.get('dy', 0)))

@app.get('/')
def home():
    return HTMLResponse(HTML)

@app.get('/tela.jpg')
@app.get('/api/tela.jpg')
def tela():
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])
        img = Image.frombytes('RGB', shot.size, shot.rgb)
    buf = io.BytesIO(); img.save(buf, 'JPEG', quality=65)
    return Response(buf.getvalue(), media_type='image/jpeg',
                    headers={'Cache-Control': 'no-store'})

@app.post('/api/comando')
async def api_comando(request: Request):
    executar(await request.json())
    return JSONResponse({'ok': True})

@app.websocket('/ws')
async def ws(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            msg = await websocket.receive_json()
            await asyncio.to_thread(executar, msg)
    except WebSocketDisconnect:
        pass

if __name__ == '__main__':
    import uvicorn
    # IPv6 com dual-stack (aceita IPv4 tambem no Windows)
    config = uvicorn.Config(app, host='::', port=8766,
                            log_level='warning', access_log=False)
    print('WebRemote rodando na porta 8766 sem senha.', flush=True)
    uvicorn.Server(config).run()
