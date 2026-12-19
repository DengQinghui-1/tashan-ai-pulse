#!/usr/bin/env python3
"""Unit tests for LingChuang Plugin/Mini-App registry, per-user toggles, and safe static serving."""
from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import server


class PluginHostTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)
        salt, pw_hash = server.hash_password("Pass123456")
        server.atomic_write_json(
            self.data_dir / "users.json",
            {"users": {"boyuan": {"display_name": "郑博元", "role": "viewer", "account_id": "boyuan", "salt": salt, "password_hash": pw_hash}}},
        )
        self.cookie = f"{server.SESSION_COOKIE}={server.sign_session(b'test-secret', 'boyuan', '郑博元', 'viewer')}"
        handler = server.make_handler(b"test-secret", self.data_dir, secure_cookie=False)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.th = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.th.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def _req(self, path: str, payload: dict | None = None, cookie: str | None = None) -> tuple[int, dict | str]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(self.base + path, data=data, method="POST" if data is not None else "GET")
        if cookie is not None:
            if cookie:
                req.add_header("Cookie", cookie)
        else:
            req.add_header("Cookie", self.cookie)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read().decode("utf-8")
                ct = resp.headers.get("Content-Type", "")
                return resp.status, json.loads(raw) if "json" in ct else raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8")
            try:
                return e.code, json.loads(raw)
            except Exception:
                return e.code, raw

    def test_discover_toggle_and_static_security(self) -> None:
        # 1. Discover reference plugins (tashancli + classical-radio), disabled by default
        code, d = self._req("/api/plugins")
        self.assertEqual(code, 200)
        by_id = {p["id"]: p for p in d["plugins"]}
        self.assertIn("tashancli", by_id)
        self.assertIn("classical-radio", by_id)
        self.assertFalse(by_id["tashancli"]["enabled"])
        self.assertFalse(by_id["classical-radio"]["enabled"])

        # 2. Toggle classical-radio ON and persist per user
        code, res = self._req("/api/my/plugins", {"plugin_id": "classical-radio", "enabled": True})
        self.assertEqual(code, 200)
        self.assertTrue(res["enabled"])

        code, d2 = self._req("/api/plugins")
        by_id2 = {p["id"]: p for p in d2["plugins"]}
        self.assertTrue(by_id2["classical-radio"]["enabled"])
        self.assertFalse(by_id2["tashancli"]["enabled"])

        # 3. Unknown plugin rejected (400)
        code, _ = self._req("/api/my/plugins", {"plugin_id": "nonexistent", "enabled": True})
        self.assertEqual(code, 400)

        # 4. Safe static serving works for README.md and tracks.json
        code, md = self._req("/plugins/README.md", cookie="")
        self.assertEqual(code, 200)
        self.assertIn("4 个标准槽位", md)
        code, tracks = self._req("/plugins/classical-radio/tracks.json", cookie="")
        self.assertEqual(code, 200)
        self.assertGreaterEqual(len(tracks["tracks"]), 1)

        # 5. Path traversal attempt blocked (404)
        code, _ = self._req("/plugins/../server.py", cookie="")
        self.assertEqual(code, 404)

    def test_pet_release_and_plugin_cors(self) -> None:
        code, rel = self._req("/api/pet-release", cookie="")
        self.assertEqual(code, 200)
        self.assertTrue(rel["ok"])
        self.assertTrue(rel["version"])
        self.assertGreaterEqual(rel["plugins_count"], 3)
        self.assertIn("digital-employee", [p["id"] for p in rel["plugins"]])

        req = urllib.request.Request(self.base + "/plugins/registry.json")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("Access-Control-Allow-Origin"), "*")


if __name__ == "__main__":
    unittest.main()
