import http.cookiejar
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import server


class AiCitizensHierarchyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)
        # Seed registry with founder boyuan, teammate yuhan, and legacy digital employee wuyuan
        server.atomic_write_json(self.data_dir / "registry.json", {
            "devices": {
                "dev-boyuan": {
                    "device_id": "dev-boyuan",
                    "device_name": "MacBook",
                    "account_id": "boyuan",
                    "account_name": "郑博元",
                    "member_type": "human",
                    "ingest_token": "tok_boyuan_human",
                },
                "dev-yuhan": {
                    "device_id": "dev-yuhan",
                    "device_name": "WinPC",
                    "account_id": "yuhan",
                    "account_name": "宇涵",
                    "member_type": "human",
                    "ingest_token": "tok_yuhan_human",
                },
                "dev-wuyuan": {
                    "device_id": "dev-wuyuan",
                    "device_name": "AUP",
                    "account_id": "wuyuan",
                    "account_name": "吾愿",
                    "member_type": "agent",
                    "ingest_token": "tok_wuyuan_legacy",
                },
            }
        })
        salt, pw_hash = server.hash_password("pass1234")
        server.atomic_write_json(self.data_dir / "users.json", {
            "users": {
                "boyuan": {
                    "username": "boyuan",
                    "display_name": "郑博元",
                    "role": "admin",
                    "account_id": "boyuan",
                    "salt": salt,
                    "password_hash": pw_hash,
                },
                "yuhan": {
                    "username": "yuhan",
                    "display_name": "宇涵",
                    "role": "member",
                    "account_id": "yuhan",
                    "salt": salt,
                    "password_hash": pw_hash,
                },
            }
        })
        # Pre-populate legacy yu_numbers where wuyuan mistakenly had 10002 to verify cleanup
        server.atomic_write_json(self.data_dir / "yu_numbers.json", {
            "by_account": {"boyuan": "10001", "wuyuan": "10002", "yuhan": "10003"},
            "next_num": 10004,
        })
        server.ensure_teams_store(self.data_dir)
        server.ensure_yu_numbers(self.data_dir)
        server.ensure_ai_citizens(self.data_dir)

        secret = server.load_or_create_secret(self.data_dir / "session_secret.key")
        self.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(secret, self.data_dir, secure_cookie=False))
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.t.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def _opener(self):
        cj = http.cookiejar.CookieJar()
        return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    def _req(self, opener, path: str, data=None, token: str = ""):
        url = self.base + path
        headers = {"Origin": self.base}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        raw = None
        if data is not None:
            raw = json.dumps(data).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=raw, headers=headers, method="POST" if data is not None else "GET")
        try:
            with opener.open(req, timeout=5) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_scheme_a_hierarchy_isolation_and_lookup(self) -> None:
        op_b = self._opener()
        op_y = self._opener()
        op_s = self._opener()
        self.assertEqual(self._req(op_b, "/api/login", {"username": "boyuan", "password": "pass1234"})[0], 200)
        self.assertEqual(self._req(op_y, "/api/login", {"username": "yuhan", "password": "pass1234"})[0], 200)
        self.assertEqual(self._req(op_s, "/api/register", {"username": "stranger", "display_name": "路人甲", "password": "pass1234", "password_confirm": "pass1234"})[0], 200)

        # 1. Verify tashan -> 80001 and wuyuan auto-migrated -> 8000101
        code, cits = self._req(op_b, "/api/citizens")
        self.assertEqual(code, 200)
        self.assertEqual(cits["my_yu_number"], "10001")
        wuyuan = next((c for c in cits["team_citizens"] if c["citizen_id"] == "wuyuan"), None)
        self.assertIsNotNone(wuyuan)
        self.assertEqual(wuyuan["yu_number"], "8000101")
        self.assertEqual(wuyuan["owner_yu_number"], "80001")
        self.assertTrue(wuyuan["citizen_token"].startswith("tqa_"))

        # Regular member yuhan can see wuyuan in team_citizens, but MUST NOT receive wuyuan's citizen_token
        code, cits_y = self._req(op_y, "/api/citizens")
        self.assertEqual(code, 200)
        wy_y = next((c for c in cits_y["team_citizens"] if c["citizen_id"] == "wuyuan"), None)
        self.assertIsNotNone(wy_y)
        self.assertNotIn("citizen_token", wy_y)

        # 2. Boyuan creates 1000101 and 1000102 personal AI citizens
        code, r1 = self._req(op_b, "/api/citizens/create", {
            "owner_type": "human",
            "name": "小玉研发助手",
            "role_title": "负责他山之石架构与 PR 复审",
            "background": "他山社区",
            "visibility": "team",
        })
        self.assertEqual(code, 201)
        c1 = r1["citizen"]
        self.assertEqual(c1["yu_number"], "1000101")
        self.assertEqual(c1["citizen_id"], "ai_1000101")
        self.assertTrue(c1["citizen_token"].startswith("tqa_"))
        tok_101 = c1["citizen_token"]

        code, r2 = self._req(op_b, "/api/citizens/create", {
            "owner_type": "human",
            "name": "科研私密助手",
            "role_title": "生物物理论文推导",
            "visibility": "private",
        })
        self.assertEqual(code, 201)
        self.assertEqual(r2["citizen"]["yu_number"], "1000102")

        # 3. Strict Token Isolation:
        # Yuhan sends a PRIVATE message to human Boyuan (#10001)
        code, _ = self._req(op_y, "/api/messages", {
            "to_member": "10001",
            "body": "博元私信：今晚一起吃饭吗？",
            "via": "human",
            "approved_by_human": True,
        })
        self.assertEqual(code, 201)

        # Yuhan sends a WORK message to AI citizen #1000101
        code, _ = self._req(op_y, "/api/messages", {
            "to_member": "1000101",
            "body": "研发助手你好，请帮我复审 PR #5",
            "via": "human",
            "approved_by_human": True,
        })
        self.assertEqual(code, 201)

        # AI citizen #1000101 polls /api/messages with its independent tqa_ token:
        # MUST see ONLY the PR #5 message, NEVER the private dinner message sent to #10001!
        anon = self._opener()
        code, ai_inbox = self._req(anon, "/api/messages?box=all", token=tok_101)
        self.assertEqual(code, 200)
        self.assertEqual(ai_inbox["my_account_id"], "ai_1000101")
        self.assertEqual(ai_inbox["my_yu_number"], "1000101")
        bodies = [m["body"] for m in ai_inbox["messages"]]
        self.assertEqual(bodies, ["研发助手你好，请帮我复审 PR #5"])

        # AI citizen #1000101 replies directly as #1000101 (L1 auto)
        code, rep = self._req(anon, "/api/messages", {
            "to_member": "yuhan",
            "body": "收到，PR #5 已复审通过！",
            "via": "agent_auto",
            "level": "L1",
        }, token=tok_101)
        self.assertEqual(code, 201)
        self.assertEqual(rep["message"]["from_account_id"], "ai_1000101")
        self.assertEqual(rep["message"]["from_name"], "小玉研发助手")
        self.assertEqual(rep["message"]["from_member_type"], "agent")

        # AI citizen token MUST NOT be allowed to use ?as_citizen= or create citizens
        self.assertEqual(self._req(anon, "/api/messages?as_citizen=wuyuan", token=tok_101)[0], 403)
        self.assertEqual(self._req(anon, "/api/citizens", token=tok_101)[0], 403)

        # 4. Owner transparent oversight (?as_citizen=ai_1000101)
        code, inspect_b = self._req(op_b, "/api/messages?box=all&as_citizen=ai_1000101")
        self.assertEqual(code, 200)
        self.assertEqual(inspect_b["viewing_as_citizen"]["yu_number"], "1000101")
        self.assertEqual(len(inspect_b["messages"]), 2)
        # Non-owner (yuhan) MUST get 403 when trying to inspect boyuan's personal AI
        self.assertEqual(self._req(op_y, "/api/messages?box=all&as_citizen=ai_1000101")[0], 403)

        # 5. Human+AI lookup card (/api/friends/lookup?q=10001)
        code, lk_y = self._req(op_y, "/api/friends/lookup?q=10001")
        self.assertEqual(code, 200)
        # Teammate yuhan sees 1000101 (team visibility) but NOT 1000102 (private), and never citizen_token
        ai_yus = [c["yu_number"] for c in lk_y["user"]["ai_citizens"]]
        self.assertEqual(ai_yus, ["1000101"])
        self.assertNotIn("citizen_token", lk_y["user"]["ai_citizens"][0])
        self.assertTrue(lk_y["user"]["ai_citizens"][0]["can_message"])

        # Stranger sees neither team-only 1000101 nor private 1000102, and gets 403 trying to message 1000101
        code, lk_s = self._req(op_s, "/api/friends/lookup?q=10001")
        self.assertEqual(code, 200)
        self.assertEqual(lk_s["user"]["ai_citizens"], [])
        self.assertEqual(self._req(op_s, "/api/messages", {
            "to_member": "1000101",
            "body": "陌生人测试",
            "via": "human",
            "approved_by_human": True,
        })[0], 403)

        # 6. Generic One-Time Digital Employee Onboarding Invite (DE-XXXXXXXX) + /agent-join.md
        with urllib.request.urlopen(self.base + "/agent-join.md", timeout=5) as r:
            self.assertEqual(r.status, 200)
            md = r.read().decode("utf-8")
            self.assertIn("/api/citizens/claim-invite", md)

        # Non-admin yuhan cannot mint team digital employee invite
        self.assertEqual(self._req(op_y, "/api/citizens/invite", {
            "owner_type": "team", "owner_team_id": "tashan", "preset_name": "星语",
        })[0], 403)

        # Admin boyuan mints a 30-min one-time invite for team tashan (#80001)
        code, inv_res = self._req(op_b, "/api/citizens/invite", {
            "owner_type": "team",
            "owner_team_id": "tashan",
            "preset_name": "星语",
            "preset_role_title": "他山生态数字员工",
        })
        self.assertEqual(code, 201)
        de_code = inv_res["invite"]["code"]
        self.assertTrue(de_code.startswith("DE-"))
        self.assertIn(de_code, inv_res["prompt_text"])

        # Headless digital employee claims the invite without any browser cookie or Origin
        req = urllib.request.Request(
            self.base + "/api/citizens/claim-invite",
            data=json.dumps({"code": de_code, "name": "星语", "device_name": "Xingyu-Server"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            self.assertEqual(r.status, 201)
            claimed = json.loads(r.read().decode("utf-8"))
        self.assertEqual(claimed["citizen"]["yu_number"], "8000102")
        self.assertEqual(claimed["citizen"]["name"], "星语")
        self.assertTrue(claimed["citizen"]["citizen_token"].startswith("tqa_"))
        self.assertTrue(claimed["device"]["ingest_token"].startswith("tq_"))

        # Second claim with the same DE- code MUST be rejected (single-use burn!)
        self.assertEqual(self._req(self._opener(), "/api/citizens/claim-invite", {
            "code": de_code, "name": "冒充者",
        })[0], 403)


if __name__ == "__main__":
    unittest.main()
