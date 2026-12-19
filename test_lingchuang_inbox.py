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
        server._AUTO_MSG_LOG.clear()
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
        self.assertIn("小玉传书", md)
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

    def test_l1_graded_circuit_breaker_policy_and_attribution(self) -> None:
        # L1 agent_auto succeeds up to 3 times per pair per 10 min, carrying device & agent attribution
        for idx in range(3):
            code, res = self._req(
                "/api/messages",
                token="tok_boyuan_123456",
                payload={
                    "to_account_id": "sunyuhan",
                    "title": f"L1 ping {idx}",
                    "body": "构建完成",
                    "level": "L1",
                    "via": "agent_auto",
                    "source_agent": "Codex",
                },
            )
            self.assertEqual(code, 201)
            msg = res["message"]
            self.assertEqual(msg["level"], "L1")
            self.assertEqual(msg["from_device_name"], "MacA")
            self.assertEqual(msg["from_agent"], "Codex")
            self.assertTrue(msg["untrusted_external_content"])

        # 4th consecutive L1 message triggers anti-loop circuit breaker (429)
        code, _ = self._req(
            "/api/messages",
            token="tok_boyuan_123456",
            payload={"to_account_id": "sunyuhan", "body": "第4条", "level": "L1", "via": "agent_auto"},
        )
        self.assertEqual(code, 429)

        # Recipient sets inbox_policy=human_only -> L1 blocked (403), L2 still allowed (201)
        server._AUTO_MSG_LOG.clear()
        server.atomic_write_json(self.data_dir / "profiles.json", {"profiles": {"sunyuhan": {"inbox_policy": "human_only"}}})
        code, _ = self._req(
            "/api/messages",
            token="tok_boyuan_123456",
            payload={"to_account_id": "sunyuhan", "body": "L1被拒", "level": "L1", "via": "agent_auto"},
        )
        self.assertEqual(code, 403)
        code, _ = self._req(
            "/api/messages",
            token="tok_boyuan_123456",
            payload={"to_account_id": "sunyuhan", "body": "L2放行", "level": "L2", "approved_by_human": True},
        )
        self.assertEqual(code, 201)

    def test_revoke_device_token(self) -> None:
        salt, pw_hash = server.hash_password("Pass123456")
        server.atomic_write_json(
            self.data_dir / "users.json",
            {"users": {"boyuan": {"display_name": "郑博元", "role": "viewer", "account_id": "boyuan", "salt": salt, "password_hash": pw_hash}}},
        )
        cookie = f"{server.SESSION_COOKIE}={server.sign_session(b'test-secret-key', 'boyuan', '郑博元', 'viewer')}"
        # Cannot revoke another member's device (403)
        req_other = urllib.request.Request(
            self.base + "/api/my/revoke-device",
            data=json.dumps({"device_id": "dev_b"}).encode("utf-8"),
            headers={"Cookie": cookie, "Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req_other, timeout=5)
        self.assertEqual(ctx.exception.code, 403)

        # Revoke own device -> old token immediately returns 401, new token works
        req_self = urllib.request.Request(
            self.base + "/api/my/revoke-device",
            data=json.dumps({"device_id": "dev_a"}).encode("utf-8"),
            headers={"Cookie": cookie, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_self, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            new_tok = json.loads(resp.read().decode("utf-8"))["ingest_token"]
        self.assertNotEqual(new_tok, "tok_boyuan_123456")
        self.assertEqual(self._req("/api/messages", token="tok_boyuan_123456")[0], 401)
        self.assertEqual(self._req("/api/messages", token=new_tok)[0], 200)


if __name__ == "__main__":
    unittest.main()
