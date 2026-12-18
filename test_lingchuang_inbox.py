#!/usr/bin/env python3
"""Unit tests for LingChuang Inbox (/api/messages, /api/messages/read, /inbox.md, /api/pet-summary)."""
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


class LingChuangInboxTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)
        server._MSG_SEND_LOG.clear()
        server.atomic_write_json(
            self.data_dir / "registry.json",
            {
                "devices": {
                    "dev_a": {
                        "device_id": "dev_a",
                        "device_name": "MacA",
                        "account_id": "boyuan",
                        "account_name": "郑博元",
                        "member_type": "human",
                        "ingest_token": "tok_boyuan_123456",
                    },
                    "dev_b": {
                        "device_id": "dev_b",
                        "device_name": "WinB",
                        "account_id": "sunyuhan",
                        "account_name": "孙宇涵",
                        "member_type": "human",
                        "ingest_token": "tok_sunyuhan_123456",
                    },
                    "dev_c": {
                        "device_id": "dev_c",
                        "device_name": "AUP",
                        "account_id": "wuyuan",
                        "account_name": "吾愿",
                        "member_type": "agent",
                        "ingest_token": "tok_wuyuan_123456",
                    },
                }
            },
        )
        handler = server.make_handler(b"test-secret-key", self.data_dir, secure_cookie=False)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.th = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.th.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def _req(self, path: str, token: str | None = None, payload: dict | None = None) -> tuple[int, dict | str]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(self.base + path, data=data, method="POST" if data is not None else "GET")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read().decode("utf-8")
                ct = resp.headers.get("Content-Type", "")
                return resp.status, json.loads(raw) if "json" in ct else raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8")
            return e.code, json.loads(raw)

    def test_send_receive_pet_summary_and_read(self) -> None:
        # 1. Protocol markdown is served
        code, md = self._req("/inbox.md")
        self.assertEqual(code, 200)
        self.assertIn("灵窗传书", md)
        self.assertIn("approved_by_human", md)

        # 2. Reject unapproved AI send & bad ref_url
        code, _ = self._req(
            "/api/messages",
            token="tok_boyuan_123456",
            payload={"to_member": "孙宇涵", "body": "hi", "approved_by_human": False},
        )
        self.assertEqual(code, 400)

        code, _ = self._req(
            "/api/messages",
            token="tok_boyuan_123456",
            payload={"to_member": "孙宇涵", "body": "hi", "ref_url": "javascript:alert(1)"},
        )
        self.assertEqual(code, 400)

        # 3. Boyuan sends approved message to Sun Yuhan by display name
        code, res = self._req(
            "/api/messages",
            token="tok_boyuan_123456",
            payload={
                "to_member": "孙宇涵",
                "title": "PR #1 Review",
                "body": "很棒，先移除 exe 即可合并。",
                "ref_url": "https://github.com/TashanGKD/tashan-ai-pulse/pull/1",
                "via": "ai_assisted_human_approved",
                "approved_by_human": True,
            },
        )
        self.assertEqual(code, 201)
        msg_id = res["message"]["id"]
        self.assertEqual(res["message"]["to_account_id"], "sunyuhan")

        # 4. Strict isolation: Wuyuan sees 0 messages
        code, wy = self._req("/api/messages?box=all", token="tok_wuyuan_123456")
        self.assertEqual(code, 200)
        self.assertEqual(len(wy["messages"]), 0)

        # 5. Sun Yuhan's pet-summary immediately surfaces unread inbox
        code, ps = self._req("/api/pet-summary", token="tok_sunyuhan_123456")
        self.assertEqual(code, 200)
        self.assertEqual(ps["inbox"]["unread_count"], 1)
        self.assertEqual(ps["inbox"]["latest"]["id"], msg_id)
        self.assertEqual(ps["inbox"]["latest"]["from_name"], "郑博元")

        # 6. Boyuan cannot mark Sun Yuhan's message read
        code, mr = self._req("/api/messages/read", token="tok_boyuan_123456", payload={"id": msg_id})
        self.assertEqual(code, 200)
        self.assertEqual(mr["marked"], 0)

        # 7. Sun Yuhan marks message read -> unread_count drops to 0
        code, mr2 = self._req("/api/messages/read", token="tok_sunyuhan_123456", payload={"id": msg_id})
        self.assertEqual(code, 200)
        self.assertEqual(mr2["marked"], 1)
        self.assertEqual(mr2["unread_count"], 0)

        code, ps2 = self._req("/api/pet-summary", token="tok_sunyuhan_123456")
        self.assertEqual(ps2["inbox"]["unread_count"], 0)
        self.assertIsNone(ps2["inbox"]["latest"])


if __name__ == "__main__":
    unittest.main()
