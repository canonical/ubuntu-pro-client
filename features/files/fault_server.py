#!/usr/bin/env python3
"""TLS server that misbehaves after the handshake.

usage: fault_server.py CERT KEY PORT MODE
  MODE=stall: read the request, then never answer (client read timeout)
  MODE=drop:  read the request, then close without answering
"""
import socket
import ssl
import sys
import threading
import time

cert, key, port, mode = sys.argv[1:5]


def handle(conn):
    try:
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = conn.recv(4096)
            if not chunk:
                return
            data += chunk
        if mode == "stall":
            time.sleep(600)
    except Exception:
        pass
    finally:
        conn.close()


# PROTOCOL_SSLv23 is the only server-capable constant on the oldest releases
ctx = ssl.SSLContext(ssl.PROTOCOL_SSLv23)
ctx.load_cert_chain(cert, key)
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", int(port)))
srv.listen(16)
while True:
    raw, _ = srv.accept()
    try:
        tls = ctx.wrap_socket(raw, server_side=True)
    except Exception:
        continue
    threading.Thread(target=handle, args=(tls,), daemon=True).start()
