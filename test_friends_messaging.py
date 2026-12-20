import http.cookiejar
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent


class TestYuNumberFriendsMessaging(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        cls.port = s.getsockname()[1]
        s.close()
        cls.tmpdir = tempfile.mkdtemp(prefix="yu_friends_")
        cls.proc = subprocess.Popen(
            [sys.executable, str(REPO / "server.py"), "serve", "--host", "127.0.0.1", "--port", str(cls.port), "--data-dir", cls.tmpdir, "--insecure-cookie"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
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
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    def _client(self):
        return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def _req(self, opener, path, data=None):
        body = json.dumps(data).encode("utf-8") if data is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(f"{self.base}{path}", data=body, headers=headers, method="POST" if data is not None else "GET")
        try:
            with opener.open(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_yu_number_friend_request_and_cross_team_messaging(self) -> None:
        c1 = self._client()
        st, _ = self._req(c1, "/api/register", {"username": "boyuan", "password": "Password123!", "display_name": "郑博元"})
        self.assertEqual(st, 200)
        st, me1 = self._req(c1, "/api/me")
        self.assertEqual(st, 200)
        self.assertEqual(me1["yu_number"], "10001")

        c2 = self._client()
        st, _ = self._req(c2, "/api/register", {"username": "guest01", "password": "Password123!", "display_name": "独立访客"})
        self.assertEqual(st, 200)
        st, me2 = self._req(c2, "/api/me")
        self.assertEqual(st, 200)
        self.assertRegex(me2["yu_number"], r"^1000[2-9]$")

        # 1. Stranger cannot message directly (0-team, not friends)
        st, err = self._req(c2, "/api/messages", {"to_account_id": "10001", "body": "你好", "via": "human", "approved_by_human": True})
        self.assertEqual(st, 403, err)

        # 2. Lookup by Yu-Number returns minimal public card only
        st, lk = self._req(c2, "/api/friends/lookup?q=10001")
        self.assertEqual(st, 200)
        self.assertEqual(lk["user"]["yu_number"], "10001")
        self.assertFalse(lk["user"]["is_friend"])
        self.assertNotIn("teams", lk["user"])
        self.assertNotIn("worldline", json.dumps(lk))

        # 3. Send friend request by Yu-Number & accept
        st, rq = self._req(c2, "/api/friends/request", {"target": "10001", "note": "想通过小玉联系你"})
        self.assertEqual(st, 201)
        req_id = rq["request"]["id"]

        st, f1 = self._req(c1, "/api/friends")
        self.assertEqual(st, 200)
        self.assertEqual(len(f1["incoming_requests"]), 1)

        st, acc = self._req(c1, "/api/friends/respond", {"request_id": req_id, "action": "accept", "ai_policy": "strategy_a"})
        self.assertEqual(st, 200)
        self.assertEqual(acc["action"], "accept")

        # 4. Now cross-team / 0-team friend CAN message directly by Yu-Number!
        st, sent = self._req(c2, "/api/messages", {"to_account_id": "10001", "body": "通过玉号发出的第一条传书", "via": "human", "approved_by_human": True})
        self.assertEqual(st, 201, sent)
        self.assertEqual(sent["message"]["to_account_id"], "boyuan")

        # 5. Contacts list includes new friend with unread_count == 1
        st, inbox1 = self._req(c1, "/api/messages?box=all&limit=20")
        self.assertEqual(st, 200)
        self.assertEqual(inbox1["my_yu_number"], "10001")
        c_guest = next((c for c in inbox1["contacts"] if c["account_id"] == "guest01"), None)
        self.assertIsNotNone(c_guest)
        self.assertEqual(c_guest["relation"], "friend")
        self.assertEqual(c_guest["unread_count"], 1)

        # 6. Block friend -> messaging denied again
        st, _ = self._req(c1, "/api/friends/policy", {"friend_account_id": "guest01", "ai_policy": "block"})
        self.assertEqual(st, 200)
        st, _ = self._req(c2, "/api/messages", {"to_account_id": "10001", "body": "被拉黑后", "via": "human", "approved_by_human": True})
        self.assertEqual(st, 403)


if __name__ == "__main__":
    unittest.main()
