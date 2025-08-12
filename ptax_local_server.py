#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import http.server, socketserver, urllib.parse, urllib.request, os, pathlib, json

PORT = 8765
ROOT = pathlib.Path(__file__).resolve().parent

BCB_BASE = "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"

class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/ptax":
            qs = urllib.parse.parse_qs(parsed.query)
            moeda = qs.get("moeda", ["USD"])[0]
            data_inicial = qs.get("dataInicial", ["01-01-2024"])[0]
            data_final = qs.get("dataFinalCotacao", ["12-31-2025"])[0]
            url = (f"{BCB_BASE}?@moeda='{urllib.parse.quote(moeda)}'"
                   f"&@dataInicial='{urllib.parse.quote(data_inicial)}'"
                   f"&@dataFinalCotacao='{urllib.parse.quote(data_final)}'"
                   f"&$top=100000&$format=json")
            try:
                req = urllib.request.Request(url, headers={"Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(data)
            except Exception as e:
                msg = {"error": str(e)}
                b = json.dumps(msg).encode("utf-8")
                self.send_response(502)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(b)
            return

        if parsed.path in ("/", "/index.html"):
            path = ROOT / "ptax_usd_cad_app_local.html"
            if path.exists():
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                with open(path, "rb") as f:
                    self.wfile.write(f.read())
                return

        return super().do_GET()

if __name__ == "__main__":
    os.chdir(str(ROOT))
    with socketserver.ThreadingTCPServer(("127.0.0.1", PORT), Handler) as httpd:
        print(f"PTAX app disponível em http://127.0.0.1:{PORT}")
        print("Ctrl+C para encerrar.")
        httpd.serve_forever()
