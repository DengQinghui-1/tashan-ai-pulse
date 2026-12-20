import base64
import hashlib
import http.cookiejar
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from urllib.parse import parse_qs, urlparse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class TestTashanSSOAndConfirmPassword(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # 1. Start mock Tashan SSO upstream server
        cls.upstream_state = {
            "codes": {},
            "sessions": {},
            "revoked": [],
            "client_id": "tashan-stone",
            "client_secret": "s" * 40,
        }
        state = cls.upstream_state

        class MockSSO(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
                if body.get("client_id") != state["client_id"] or body.get("client_secret") != state["client_secret"]:
                    self.send_response(403); self.end_headers(); return
                if self.path == "/api/auth/sso/token":
                    code = body.get("code")
                    verifier = body.get("code_verifier") or ""
                    rec = state["codes"].pop(code, None)
                    if not rec:
                        self.send_response(400); self.end_headers(); return
                    chal = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
                    if chal != rec["challenge"] or body.get("redirect_uri") != rec["redirect_uri"]:
                        self.send_response(400); self.end_headers(); return
                    st = "up_sess_" + "a" * 32
                    exp = int(time.time()) + 3600
                    state["sessions"][st] = {"active": True, "expires_at": exp}
                    resp = {
                        "session_token": st,
                        "expires_at": exp,
                        "recheck_seconds": 5,
                        "user": {
                            "user_id": 42,
                            "username": "boyuan_sso",
                            "is_guest": False,
                            "profile": {"version": 1, "display_name": "郑博元（他山）"},
                        },
                    }
                    out = json.dumps(resp).encode("utf-8")
                    self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
                    return
                if self.path == "/api/auth/sso/session/check":
                    st = body.get("session_token")
                    rec = state["sessions"].get(st) or {"active": False}
                    out = json.dumps(rec).encode("utf-8")
                    self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
                    return
                if self.path == "/api/auth/sso/session/revoke":
                    st = body.get("session_token")
                    state["revoked"].append(st)
                    if st in state["sessions"]:
                        state["sessions"][st]["active"] = False
                    out = b'{"ok":true}'
                    self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
                    return
                self.send_response(404); self.end_headers()

        cls.mock_srv = HTTPServer(("127.0.0.1", 0), MockSSO)
        cls.mock_port = cls.mock_srv.server_address[1]
        cls.mock_thread = threading.Thread(target=cls.mock_srv.serve_forever, daemon=True)
        cls.mock_thread.start()

        # 2. Start Tashan Stone server with site.json configured
        s = socket.socket(); s.bind(("127.0.0.1", 0)); cls.port = s.getsockname()[1]; s.close()
        cls.tmpdir = tempfile.mkdtemp(prefix="tashan_sso_")
        site_cfg = {
            "loginUrl": f"http://127.0.0.1:{cls.mock_port}/sso/login",
            "apiBase": f"http://127.0.0.1:{cls.mock_port}/api",
            "origin": f"http://127.0.0.1:{cls.port}",
            "clientId": state["client_id"],
            "clientSecret": state["client_secret"],
            "demo": True,
        }
        Path(cls.tmpdir, "tashan_sso_site.json").write_text(json.dumps(site_cfg), encoding="utf-8")
        cls.proc = subprocess.Popen(
            [sys.executable, str(REPO / "server.py"), "serve", "--host", "127.0.0.1", "--port", str(cls.port), "--data-dir", cls.tmpdir, "--insecure-cookie"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(40):
            try:
                urllib.request.urlopen(f"{cls.base}/api/health", timeout=1)
                break
            except Exception:
                time.sleep(0.15)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=3)
        except Exception:
            cls.proc.kill()
        cls.mock_srv.shutdown()
        cls.mock_srv.server_close()
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    def _client(self):
        cj = http.cookiejar.CookieJar()
        return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj), _NoRedirect)

    def _req(self, op, path, data=None):
        b = json.dumps(data).encode("utf-8") if data is not None else None
        h = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(f"{self.base}{path}", data=b, headers=h, method="POST" if data is not None else "GET")
        try:
            with op.open(req, timeout=5) as resp:
                raw = resp.read().decode("utf-8")
                return resp.status, (json.loads(raw) if raw.startswith("{") else raw), resp.headers
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8")
            return e.code, (json.loads(raw) if raw.startswith("{") else raw), e.headers

    def test_confirm_password_mismatch_and_full_pkce_sso_flow(self) -> None:
        # 1. Confirm password mismatch rejected
        c_reg = self._client()
        st, body, _ = self._req(c_reg, "/api/register", {
            "username": "boyuan", "display_name": "郑博元", "password": "Password123!", "password_confirm": "Mismatch999!"
        })
        self.assertEqual(st, 400)
        self.assertIn("不一致", body.get("error", ""))

        # Register legacy 'boyuan' (gets Yu-Number 10001)
        st, _, _ = self._req(c_reg, "/api/register", {
            "username": "boyuan", "display_name": "郑博元", "password": "Password123!", "password_confirm": "Password123!"
        })
        self.assertEqual(st, 200)

        # 2. Unauthenticated /api/me reports sso_enabled=True
        c_sso = self._client()
        st, me0, _ = self._req(c_sso, "/api/me")
        self.assertEqual(st, 401)
        self.assertTrue(me0.get("sso_enabled"))

        # 3. GET /auth/login redirects to Tashan SSO with PKCE S256
        st, _, hdrs = self._req(c_sso, "/auth/login")
        self.assertEqual(st, 302)
        loc = hdrs.get("Location") or ""
        qs = parse_qs(urlparse(loc).query)
        self.assertEqual(qs["sso_client"][0], "tashan-stone")
        self.assertEqual(qs["sso_code_challenge_method"][0], "S256")
        self.upstream_state["codes"]["code_xyz"] = {
            "challenge": qs["sso_code_challenge"][0],
            "redirect_uri": qs["sso_redirect"][0],
        }

        # 4. GET /auth/callback exchanges code+verifier & establishes session
        st, _, hdrs = self._req(c_sso, f"/auth/callback?code=code_xyz&state={qs['sso_state'][0]}")
        self.assertEqual(st, 302)
        self.assertIn("#workspace", hdrs.get("Location") or "")

        st, me1, _ = self._req(c_sso, "/api/me")
        self.assertEqual(st, 200)
        self.assertEqual(me1["sso_sub"], "topiclab:42")
        self.assertEqual(me1["account_id"], "ts_42")

        # 5. Claim legacy 'boyuan' account -> inherits Yu-Number 10001!
        st, cl, _ = self._req(c_sso, "/api/my/claim-legacy", {"username": "boyuan", "password": "Password123!"})
        self.assertEqual(st, 200, cl)
        self.assertEqual(cl["account_id"], "boyuan")
        self.assertEqual(cl["yu_number"], "10001")

        st, me2, _ = self._req(c_sso, "/api/me")
        self.assertEqual(st, 200)
        self.assertEqual(me2["account_id"], "boyuan")
        self.assertEqual(me2["yu_number"], "10001")

        # 6. Logout revokes upstream session
        st, _, _ = self._req(c_sso, "/api/logout", {})
        self.assertEqual(st, 200)
        self.assertTrue(len(self.upstream_state["revoked"]) >= 1)


if __name__ == "__main__":
    unittest.main()
