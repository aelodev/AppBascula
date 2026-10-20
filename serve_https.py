#!/usr/bin/env python3
"""
Servidor local HTTPS para Web Bluetooth en iPhone / red local.
Sirve index.html en https://192.168.18.58:8443
"""
import http.server
import ssl
import os

PORT = 8443
DIRECTORY = "/home/lucenabo/Dev/AppBascula"

class CustomHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def end_headers(self):
        # Permisos para Web Bluetooth si aplican
        self.send_header('Permissions-Policy', 'bluetooth=*')
        self.send_header('Access-Control-Allow-Origin', '*')
        super().end_headers()

server_address = ('0.0.0.0', PORT)
httpd = http.server.HTTPServer(server_address, CustomHandler)

ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain(
    certfile=os.path.join(DIRECTORY, "server.crt"),
    keyfile=os.path.join(DIRECTORY, "server.key")
)
httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)

print(f"🔒 Servidor HTTPS activo en https://192.168.18.58:{PORT}/")
try:
    httpd.serve_forever()
except KeyboardInterrupt:
    print("\nServidor detenido.")
