"""Offline DSH fixtures. Run with python -m unittest -v test_dsh."""
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import agent


def event(kind, seq, **data):
    return dict(type=kind, seq=seq, time=int(time.time() * 1000) - 10000, data=data)


def call(seq, step=1, **usage):
    return event("assistant/message", seq, turn=1, step=step,
                 message={"source": {"model": "deepseek-v4-flash"}, "content": "PRIVATE"},
                 usage=dict(inputTokens=10, outputTokens=5, cacheReadTokens=50,
                            cacheWriteTokens=3, reasoningTokens=2) | usage)


def lines(*rows):
    return b"".join(json.dumps(row).encode() + b"\n" for row in rows)


class DshTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.cache = self.home / "cache.json"
        for override in (patch.object(Path, "home", return_value=self.home),
                         patch.dict(os.environ, DSH_HOME=str(self.home / "custom"))):
            override.start()
            self.addCleanup(override.stop)
        self.root = self.home / "custom" / "sessions"
        self.header = dict(type="session", version=4, id="PRIVATE", cwd="PRIVATE")
        self.user = event("user/message", 0, source={"kind": "user"}, content="PRIVATE")

    def write(self, *rows, project="PRIVATE", name="session.v4.jsonl"):
        path = self.root / project / "session-PRIVATE" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(lines(self.header, *rows))
        return path

    def collect(self):
        return agent.collect_desktop_all_tools(self.cache)

    def test_generations_workspaces_and_cache(self):
        self.write(call(0, inputTokens=999), name="session.jsonl")
        self.write(call(0, inputTokens=999), name="session.v3.jsonl")
        self.write(call(0, inputTokens=999), name="session.v5.jsonl.tmp")
        path = self.write(call(0))
        self.write(call(0), project="other")
        data = self.collect()
        self.assertEqual(data["scopes"]["all"], dict(calls=2, input=26, output=10, cache_read=100, thinking=4))
        self.assertEqual(data["by_tool"]["dsh"], data["scopes"])
        self.assertEqual(data["by_model_7d"][0]["model"], "[dsh] deepseek-v4-flash")
        with patch.object(agent, "scan_dsh_file", wraps=agent.scan_dsh_file) as scan:
            self.assertEqual(self.collect(), data)
            scan.assert_not_called()
            with path.open("ab") as f:
                f.write(lines(call(1, step=2)))
            self.assertEqual(self.collect()["scopes"]["all"]["calls"], 3)
            scan.assert_called_once_with(path)

    def test_attempt_replacement_retry_and_partial_tail(self):
        chunk = {"type": "chunk", "chunk": {"type": "usage", "usage": {"inputTokens": 7, "outputTokens": 1}}}
        path = self.write(event("assistant/attempt", 0, turn=1, step=1, stream=[chunk, chunk]),
                          event("llm/retry-started", 1, turn=1, step=1),
                          call(2, inputTokens=999), call(3), call(3, step=2),
                          call(4, step=2, inputTokens=-3))
        with path.open("ab") as f:
            f.write(b'{"type":"assistant/message"')
        self.assertEqual(self.collect()["scopes"]["all"],
                         dict(calls=2, input=20, output=6, cache_read=50, thinking=2))

    def test_seed_human_activity_and_private_fields(self):
        self.header["isSeeded"] = True
        self.write(self.user, call(1), event("session/end-seed", 2, inherited=True),
                   event("user/message", 3, source={"kind": "system"}),
                   dict(self.user, seq=4), call(5))
        sessions = {}
        data = agent.collect_desktop_all_tools(self.cache, dsh_sessions=sessions)
        self.assertEqual(data["scopes"]["all"]["calls"], 1)
        self.assertEqual(data["activity_by_day"][-1]["human_turns"], 1)
        self.assertEqual(data["activity_by_day"][-1]["ai_min"], 1)
        wl = agent.build_worldline_24h(write_local_map=False, dsh_sessions=sessions)
        self.assertEqual(wl, agent.build_worldline_24h(now_ts=wl["window_end"], write_local_map=False))
        self.assertEqual(len(wl["nodes"]), 1)
        self.assertEqual(wl["nodes"][0]["engine"], "dsh")
        self.assertEqual(wl["nodes"][0]["cache_read"], 50)
        self.assertNotIn("PRIVATE", json.dumps([data, wl]) + self.cache.read_text())

    def test_cst_day_and_worldline_cutoff(self):
        self.header["origin"] = "subagent"
        self.write(self.user, dict(call(1), time=1704038400000))
        data = self.collect()
        self.assertEqual(data["by_day"][0]["date"], "2024-01-01")
        self.assertEqual(data["activity_by_day"][0]["human_turns"], 0)
        self.assertEqual(agent.build_worldline_24h(write_local_map=False)["nodes"], [])

    def test_zstd_multiple_frames(self):
        try:
            from compression.zstd import compress
        except ImportError:
            try:
                from zstandard import ZstdCompressor
            except ImportError:
                self.skipTest("No Zstandard decoder")
            compress = ZstdCompressor().compress
        path = self.write(name="session.v4.jsonl.zstd")
        path.write_bytes(compress(lines(self.header)) + compress(lines(call(0))) + compress(lines(call(1, 2))))
        self.assertEqual(self.collect()["scopes"]["all"]["calls"], 2)

    def test_invalid_log_does_not_block_other_sessions(self):
        self.write().write_bytes(b"not a session\n")
        self.write(call(0), project="ok")
        self.assertEqual(self.collect()["scopes"]["all"]["calls"], 1)

    def test_incomplete_seed_and_unrecognized_model(self):
        self.header["isSeeded"] = True
        self.write(call(0))
        self.assertNotIn("dsh", self.collect()["by_tool"])
        self.header["isSeeded"] = False
        msg = call(0)
        msg["data"]["message"]["source"]["model"] = "PRIVATE model label"
        self.write(msg, project="other")
        result = self.collect()
        self.assertEqual(result["by_model_7d"][0]["model"], "[dsh] dsh-unknown")
        self.assertNotIn("PRIVATE", json.dumps(result))

    def test_default_home_uncompressed_and_size_limit(self):
        with patch.dict(os.environ, DSH_HOME=" "):
            self.assertEqual(agent.dsh_root(), self.home / ".dsh" / "sessions")
        path = self.write(call(0))
        with patch.object(agent, "MAX_FILE_BYTES", path.stat().st_size - 1):
            with self.assertRaises(ValueError):
                agent.scan_dsh_file(path)
