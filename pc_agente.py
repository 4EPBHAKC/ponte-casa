#!/usr/bin/env python3
"""Agente do PC: recebe /desliga da ponte (mesma rede) e desliga o Windows.

Roda no PC (Windows, Python 3). Segredo compartilhado com a ponte:
variavel de ambiente PONTE_SEGREDO ou arquivo ponte_segredo.txt ao lado
deste script. Nunca coloque o segredo no chat nem no repositorio.

Uso: python pc_agente.py
Pra iniciar junto com o Windows: Win+R, shell:startup, atalho pra este
arquivo (ou pythonw pc_agente.py pra rodar sem janela).
"""
import os
import socket
import subprocess
import sys

PORTA = 8765


def segredo():
    valor = os.environ.get("PONTE_SEGREDO", "").strip()
    if valor:
        return valor
    caminho = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "ponte_segredo.txt")
    try:
        with open(caminho, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def main():
    esperado = segredo()
    if not esperado:
        print("FALTA o segredo: crie ponte_segredo.txt ao lado do script "
              "ou defina PONTE_SEGREDO. Mesmo valor do ~/.ponte.env da ponte.")
        return 1
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind(("0.0.0.0", PORTA))
    servidor.listen(1)
    print(f"Agente do PC ouvindo na porta {PORTA}.")
    while True:
        conexao, endereco = servidor.accept()
        with conexao:
            dados = conexao.recv(1024).decode("utf-8", "replace").strip()
            recebido, _, comando = dados.partition(" ")
            if recebido != esperado:
                print("Comando recusado de", endereco)
                conexao.sendall(b"recusado")
                continue
            if comando == "/desliga":
                print("Desligando em 10 segundos...")
                conexao.sendall(b"desligando")
                subprocess.run(["shutdown", "/s", "/t", "10"])
            elif comando == "/cancela_desliga":
                subprocess.run(["shutdown", "/a"])
                conexao.sendall(b"cancelado")
            elif comando == "/suspende":
                conexao.sendall(b"suspendendo")
                subprocess.run(["rundll32.exe", "powrprof.dll,SetSuspendState",
                                "0,1,0"])
            else:
                conexao.sendall(b"comando desconhecido")


if __name__ == "__main__":
    sys.exit(main())
