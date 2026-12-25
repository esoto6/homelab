import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer


class RewriteTests(unittest.TestCase):
    def test_reconcile(self):
        records = [{"domain": "adguard.rubberduckops.com", "answer": "192.0.2.7"},
                   {"domain": "other.home.arpa", "answer": "192.0.2.5"},
                   {"domain": "grafana.home.arpa", "answer": "192.0.2.6"}]
        writes = []

        class API(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(records).encode())

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                writes.append(self.path)
                if self.command == "PUT":
                    records[records.index(body["target"])] = body["update"]
                else:
                    records.append(body)
                self.send_response(200)
                self.end_headers()

            do_PUT = do_POST

        server = HTTPServer(("127.0.0.1", 0), API)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        options = dict(adguard_url=f"http://127.0.0.1:{server.server_port}",
                       adguard_username="test", adguard_password="test",
                       homelab_ips={"grafana": "192.0.2.1", "traefik": "192.0.2.2"})

        def run(*args):
            return subprocess.run(
                [str(Path(sys.executable).with_name("ansible-playbook")), "site.yml",
                 "--limit", "localhost", "--tags", "adguard", "-e", json.dumps(options), *args],
                cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
                env={**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"})

        for args in [("--check",), (), ()]:
            result = run(*args)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Skipping docker.home.arpa", result.stdout)
            self.assertEqual(writes, [] if args else ["/control/rewrite/update", "/control/rewrite/add"] * 2)
        self.assertEqual({r["domain"]: r["answer"] for r in records}, {
            "other.home.arpa": "192.0.2.5", "grafana.home.arpa": "192.0.2.1",
            "traefik.home.arpa": "192.0.2.2", "*.rubberduckops.com": "192.0.2.2",
            "adguard.rubberduckops.com": "192.0.2.2",
        })
        records.append(records[2])
        self.assertNotEqual(run().returncode, 0)
        self.assertEqual(len(writes), 4)
