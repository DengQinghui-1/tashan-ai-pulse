#!/usr/bin/env python3
"""Local demo server with clean anonymized data for rendering the 16:9 product promo video."""
from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent

# Mutable demo pet state so live interactions in the video actually persist across frames!
PET_PREFS = {
    "name": "他山之石",
    "skin": "auto",
    "visible": True,
    "updated_at": "2026-12-18T22:00:00+08:00",
}

def make_slots(active_ranges: list[tuple[int, int, int]]) -> str:
    arr = [0] * 96
    for s, e, val in active_ranges:
        for i in range(max(0, s), min(96, e)):
            arr[i] = max(arr[i], val)
    return "".join(str(x) for x in arr)

LIN_ACT_TODAY = {
    "date": "2026-12-18",
    "human_turns": 148,
    "human_min": 234,
    "ai_min": 396,
    "ai_only_min": 162,
    "human_slots": make_slots([(36, 42, 6), (44, 48, 8), (54, 62, 7), (64, 72, 9), (80, 86, 6)]),
    "ai_slots": make_slots([(8, 16, 4), (36, 51, 9), (54, 76, 9), (79, 90, 8)]),
}

LIN_ACT_DAYS = [
    {
        "date": "2026-12-12", "human_turns": 92, "human_min": 145, "ai_min": 280, "ai_only_min": 135,
        "human_slots": make_slots([(38, 46, 6), (56, 66, 7), (78, 84, 5)]),
        "ai_slots": make_slots([(38, 50, 8), (56, 72, 9), (78, 88, 7)]),
    },
    {
        "date": "2026-12-13", "human_turns": 110, "human_min": 170, "ai_min": 310, "ai_only_min": 140,
        "human_slots": make_slots([(40, 48, 7), (58, 68, 8), (80, 86, 6)]),
        "ai_slots": make_slots([(12, 20, 4), (40, 52, 8), (58, 74, 9), (80, 90, 7)]),
    },
    {
        "date": "2026-12-14", "human_turns": 136, "human_min": 210, "ai_min": 420, "ai_only_min": 210,
        "human_slots": make_slots([(36, 44, 7), (54, 66, 9), (76, 84, 6)]),
        "ai_slots": make_slots([(4, 14, 5), (36, 52, 9), (54, 74, 9), (76, 92, 8)]),
    },
    {
        "date": "2026-12-15", "human_turns": 124, "human_min": 195, "ai_min": 365, "ai_only_min": 170,
        "human_slots": make_slots([(38, 46, 6), (56, 68, 8), (80, 86, 5)]),
        "ai_slots": make_slots([(38, 52, 8), (56, 76, 9), (80, 90, 7)]),
    },
    {
        "date": "2026-12-16", "human_turns": 168, "human_min": 265, "ai_min": 490, "ai_only_min": 225,
        "human_slots": make_slots([(34, 46, 8), (54, 70, 9), (78, 88, 7)]),
        "ai_slots": make_slots([(6, 18, 5), (34, 52, 9), (54, 76, 9), (78, 94, 8)]),
    },
    {
        "date": "2026-12-17", "human_turns": 140, "human_min": 220, "ai_min": 385, "ai_only_min": 165,
        "human_slots": make_slots([(36, 44, 7), (56, 68, 8), (78, 86, 6)]),
        "ai_slots": make_slots([(36, 50, 8), (56, 74, 9), (78, 92, 8)]),
    },
    LIN_ACT_TODAY,
]

SU_ACT_TODAY = {
    "date": "2026-12-18", "human_turns": 96, "human_min": 152, "ai_min": 248, "ai_only_min": 96,
    "human_slots": make_slots([(38, 46, 7), (56, 64, 8), (78, 84, 5)]),
    "ai_slots": make_slots([(38, 50, 8), (56, 70, 9), (78, 88, 7)]),
}

CHEN_ACT_TODAY = {
    "date": "2026-12-18", "human_turns": 74, "human_min": 118, "ai_min": 196, "ai_only_min": 78,
    "human_slots": make_slots([(40, 48, 6), (60, 68, 7)]),
    "ai_slots": make_slots([(40, 52, 8), (60, 74, 8), (82, 88, 6)]),
}

WUYUAN_ACT_TODAY = {
    "date": "2026-12-18", "human_turns": 18, "human_min": 22, "ai_min": 145, "ai_only_min": 123,
    "human_slots": make_slots([(42, 44, 4), (62, 64, 4)]),
    "ai_slots": make_slots([(10, 14, 5), (42, 50, 8), (62, 72, 8), (82, 88, 6)]),
}

def build_demo_dashboard() -> dict:
    accounts = [
        {
            "account_id": "linzhiyao",
            "account_name": "林知遥",
            "member_type": "human",
            "status_text": "多尺度相分离模拟与论文复现",
            "pet_prefs": dict(PET_PREFS),
            "last_active_at": "2026-12-18T22:18:00+08:00",
            "online_devices": 1,
            "scopes": {
                "today": {"calls": 842, "input": 12_840_000, "output": 2_420_000, "thinking": 410_000, "cache_read": 298_000_000},
                "7d":    {"calls": 5620, "input": 138_200_000, "output": 21_400_000, "thinking": 3_200_000, "cache_read": 3_420_000_000},
                "all":   {"calls": 9840, "input": 228_500_000, "output": 36_100_000, "thinking": 5_400_000, "cache_read": 5_810_000_000},
            },
            "by_tool": {
                "antigravity": {
                    "today": {"calls": 520, "input": 9_620_000, "output": 1_780_000, "thinking": 310_000, "cache_read": 210_000_000},
                    "7d":    {"calls": 3420, "input": 106_400_000, "output": 15_900_000, "thinking": 2_400_000, "cache_read": 2_610_000_000},
                    "all":   {"calls": 6120, "input": 176_000_000, "output": 26_800_000, "thinking": 4_100_000, "cache_read": 4_400_000_000},
                },
                "codex": {
                    "today": {"calls": 322, "input": 3_220_000, "output": 640_000, "thinking": 100_000, "cache_read": 88_000_000},
                    "7d":    {"calls": 2200, "input": 31_800_000, "output": 5_500_000, "thinking": 800_000, "cache_read": 810_000_000},
                    "all":   {"calls": 3720, "input": 52_500_000, "output": 9_300_000, "thinking": 1_300_000, "cache_read": 1_410_000_000},
                },
            },
            "by_day": [
                {"date": "2026-12-12", "calls": 610, "input": 14_200_000, "output": 2_100_000, "cache_read": 340_000_000},
                {"date": "2026-12-13", "calls": 720, "input": 17_800_000, "output": 2_700_000, "cache_read": 410_000_000},
                {"date": "2026-12-14", "calls": 890, "input": 22_400_000, "output": 3_400_000, "cache_read": 530_000_000},
                {"date": "2026-12-15", "calls": 780, "input": 19_600_000, "output": 3_100_000, "cache_read": 490_000_000},
                {"date": "2026-12-16", "calls": 1020, "input": 27_900_000, "output": 4_200_000, "cache_read": 720_000_000},
                {"date": "2026-12-17", "calls": 758, "input": 23_460_000, "output": 3_480_000, "cache_read": 632_000_000},
                {"date": "2026-12-18", "calls": 842, "input": 12_840_000, "output": 2_420_000, "cache_read": 298_000_000},
            ],
            "by_model_7d": [
                {"model": "[antigravity] gemini-4-neon-medium", "calls": 2180, "input": 72_400_000, "output": 10_600_000, "cache_read": 1_820_000_000},
                {"model": "[codex] gpt-6.3-astra", "calls": 1820, "input": 26_100_000, "output": 4_700_000, "cache_read": 680_000_000},
                {"model": "[antigravity] gemini-4-neon-high", "calls": 690, "input": 21_500_000, "output": 3_400_000, "cache_read": 490_000_000},
                {"model": "[antigravity] gemini-4-carbon-medium", "calls": 550, "input": 12_500_000, "output": 1_900_000, "cache_read": 300_000_000},
            ],
            "activity_by_day": LIN_ACT_DAYS,
            "activity_today": LIN_ACT_TODAY,
            "activity_7d": {"human_turns": 944, "human_min": 1439, "ai_min": 2646, "ai_only_min": 1207},
            "quota": {"gemini_weekly_remaining_pct": 64, "gemini_5h_remaining_pct": 92},
            "devices": [
                {
                    "device_id": "mac-studio", "device_name": "Mac 主力机", "account_id": "linzhiyao", "account_name": "林知遥",
                    "member_type": "human", "platform": "darwin", "online": True, "stale_minutes": 1,
                    "updated_at": "2026-12-18T22:18:00+08:00",
                    "scopes": {
                        "today": {"calls": 842, "input": 12_840_000, "output": 2_420_000, "cache_read": 298_000_000},
                        "7d":    {"calls": 5620, "input": 138_200_000, "output": 21_400_000, "cache_read": 3_420_000_000},
                        "all":   {"calls": 9840, "input": 228_500_000, "output": 36_100_000, "cache_read": 5_810_000_000},
                    },
                    "by_tool": {
                        "antigravity": {"today": {"calls": 520, "input": 9_620_000, "output": 1_780_000}, "7d": {"calls": 3420, "input": 106_400_000, "output": 15_900_000}, "all": {"calls": 6120, "input": 176_000_000, "output": 26_800_000}},
                        "codex": {"today": {"calls": 322, "input": 3_220_000, "output": 640_000}, "7d": {"calls": 2200, "input": 31_800_000, "output": 5_500_000}, "all": {"calls": 3720, "input": 52_500_000, "output": 9_300_000}},
                    },
                    "quota_sources": {},
                }
            ],
        },
        {
            "account_id": "suwanxing",
            "account_name": "苏晚星",
            "member_type": "human",
            "status_text": "蛋白质折叠轨迹可视化工具",
            "pet_prefs": {"name": "星尘玉", "skin": "amber", "visible": True},
            "last_active_at": "2026-12-18T22:15:00+08:00",
            "online_devices": 1,
            "scopes": {
                "today": {"calls": 462, "input": 5_920_000, "output": 1_140_000, "cache_read": 112_000_000},
                "7d":    {"calls": 2840, "input": 38_400_000, "output": 6_800_000, "cache_read": 820_000_000},
                "all":   {"calls": 4120, "input": 54_000_000, "output": 9_600_000, "cache_read": 1_150_000_000},
            },
            "by_tool": {
                "antigravity": {"today": {"calls": 280, "input": 3_620_000, "output": 680_000}, "7d": {"calls": 1740, "input": 23_400_000, "output": 4_100_000}, "all": {"calls": 2520, "input": 33_000_000, "output": 5_800_000}},
                "claude": {"today": {"calls": 182, "input": 2_300_000, "output": 460_000}, "7d": {"calls": 1100, "input": 15_000_000, "output": 2_700_000}, "all": {"calls": 1600, "input": 21_000_000, "output": 3_800_000}},
            },
            "by_day": [], "by_model_7d": [],
            "activity_by_day": [SU_ACT_TODAY], "activity_today": SU_ACT_TODAY,
            "activity_7d": {"human_turns": 520, "human_min": 840, "ai_min": 1490, "ai_only_min": 650},
            "quota": {},
            "devices": [
                {
                    "device_id": "su-air", "device_name": "MacBook Air", "account_id": "suwanxing", "account_name": "苏晚星",
                    "member_type": "human", "platform": "darwin", "online": True, "stale_minutes": 3,
                    "updated_at": "2026-12-18T22:15:00+08:00",
                    "scopes": {
                        "today": {"calls": 462, "input": 5_920_000, "output": 1_140_000, "cache_read": 112_000_000},
                        "7d":    {"calls": 2840, "input": 38_400_000, "output": 6_800_000, "cache_read": 820_000_000},
                        "all":   {"calls": 4120, "input": 54_000_000, "output": 9_600_000, "cache_read": 1_150_000_000},
                    },
                    "by_tool": {
                        "antigravity": {"today": {"calls": 280, "input": 3_620_000, "output": 680_000}, "7d": {"calls": 1740, "input": 23_400_000, "output": 4_100_000}, "all": {"calls": 2520, "input": 33_000_000, "output": 5_800_000}},
                        "claude": {"today": {"calls": 182, "input": 2_300_000, "output": 460_000}, "7d": {"calls": 1100, "input": 15_000_000, "output": 2_700_000}, "all": {"calls": 1600, "input": 21_000_000, "output": 3_800_000}},
                    },
                    "quota_sources": {},
                }
            ],
        },
        {
            "account_id": "chenmingyuan",
            "account_name": "陈明远",
            "member_type": "human",
            "status_text": "科研文献知识图谱自动构建",
            "pet_prefs": {"name": "青金石", "skin": "lapis", "visible": True},
            "last_active_at": "2026-12-18T22:11:00+08:00",
            "online_devices": 1,
            "scopes": {
                "today": {"calls": 318, "input": 3_480_000, "output": 760_000, "cache_read": 94_000_000},
                "7d":    {"calls": 2180, "input": 29_600_000, "output": 5_900_000, "cache_read": 690_000_000},
                "all":   {"calls": 3290, "input": 42_100_000, "output": 8_200_000, "cache_read": 980_000_000},
            },
            "by_tool": {
                "codex": {"today": {"calls": 318, "input": 3_480_000, "output": 760_000}, "7d": {"calls": 2180, "input": 29_600_000, "output": 5_900_000}, "all": {"calls": 3290, "input": 42_100_000, "output": 8_200_000}},
            },
            "by_day": [], "by_model_7d": [],
            "activity_by_day": [CHEN_ACT_TODAY], "activity_today": CHEN_ACT_TODAY,
            "activity_7d": {"human_turns": 410, "human_min": 680, "ai_min": 1120, "ai_only_min": 440},
            "quota": {},
            "devices": [
                {
                    "device_id": "chen-ws", "device_name": "实验室工作站", "account_id": "chenmingyuan", "account_name": "陈明远",
                    "member_type": "human", "platform": "win32", "online": True, "stale_minutes": 7,
                    "updated_at": "2026-12-18T22:11:00+08:00",
                    "scopes": {
                        "today": {"calls": 318, "input": 3_480_000, "output": 760_000, "cache_read": 94_000_000},
                        "7d":    {"calls": 2180, "input": 29_600_000, "output": 5_900_000, "cache_read": 690_000_000},
                        "all":   {"calls": 3290, "input": 42_100_000, "output": 8_200_000, "cache_read": 980_000_000},
                    },
                    "by_tool": {
                        "codex": {"today": {"calls": 318, "input": 3_480_000, "output": 760_000}, "7d": {"calls": 2180, "input": 29_600_000, "output": 5_900_000}, "all": {"calls": 3290, "input": 42_100_000, "output": 8_200_000}},
                    },
                    "quota_sources": {},
                }
            ],
        },
        {
            "account_id": "aup-wuyuan",
            "account_name": "吾愿",
            "member_type": "agent",
            "status_text": "7×24 社区公众号排版与社群协作",
            "pet_prefs": {"name": "吾愿", "skin": "jade", "visible": True},
            "last_active_at": "2026-12-18T22:17:00+08:00",
            "online_devices": 1,
            "scopes": {
                "today": {"calls": 64, "input": 1_240_000, "output": 210_000, "cache_read": 42_000_000},
                "7d":    {"calls": 298, "input": 6_400_000, "output": 1_120_000, "cache_read": 215_000_000},
                "all":   {"calls": 510, "input": 11_200_000, "output": 1_960_000, "cache_read": 390_000_000},
            },
            "by_tool": {
                "antigravity": {"today": {"calls": 64, "input": 1_240_000, "output": 210_000}, "7d": {"calls": 298, "input": 6_400_000, "output": 1_120_000}, "all": {"calls": 510, "input": 11_200_000, "output": 1_960_000}},
            },
            "by_day": [], "by_model_7d": [],
            "activity_by_day": [WUYUAN_ACT_TODAY], "activity_today": WUYUAN_ACT_TODAY,
            "activity_7d": {"human_turns": 82, "human_min": 96, "ai_min": 680, "ai_only_min": 584},
            "quota": {},
            "devices": [
                {
                    "device_id": "aup-node", "device_name": "云端数字员工节点", "account_id": "aup-wuyuan", "account_name": "吾愿",
                    "member_type": "agent", "platform": "linux", "online": True, "stale_minutes": 2,
                    "updated_at": "2026-12-18T22:17:00+08:00",
                    "scopes": {
                        "today": {"calls": 64, "input": 1_240_000, "output": 210_000, "cache_read": 42_000_000},
                        "7d":    {"calls": 298, "input": 6_400_000, "output": 1_120_000, "cache_read": 215_000_000},
                        "all":   {"calls": 510, "input": 11_200_000, "output": 1_960_000, "cache_read": 390_000_000},
                    },
                    "by_tool": {
                        "antigravity": {"today": {"calls": 64, "input": 1_240_000, "output": 210_000}, "7d": {"calls": 298, "input": 6_400_000, "output": 1_120_000}, "all": {"calls": 510, "input": 11_200_000, "output": 1_960_000}},
                    },
                    "quota_sources": {"antigravity": "他山共享池"},
                }
            ],
        },
    ]

    return {
        "server_time": "2026-12-18T22:18:24+08:00",
        "my_account_id": "linzhiyao",
        "summary": {
            "accounts_count": 4,
            "humans_count": 3,
            "agents_count": 1,
            "devices_count": 4,
            "online_devices": 4,
            "totals": {
                "today": {"calls": 1686, "input": 23_480_000, "output": 4_530_000, "cache_read": 546_000_000},
                "7d":    {"calls": 10938, "input": 212_600_000, "output": 35_220_000, "cache_read": 5_145_000_000},
                "all":   {"calls": 17760, "input": 335_800_000, "output": 55_860_000, "cache_read": 8_330_000_000},
            },
            "by_tool": {
                "antigravity": {"today": {"calls": 864, "input": 14_480_000, "output": 2_670_000}, "7d": {"calls": 5458, "input": 136_200_000, "output": 21_120_000}, "all": {"calls": 9150, "input": 220_200_000, "output": 34_560_000}},
                "codex": {"today": {"calls": 640, "input": 6_700_000, "output": 1_400_000}, "7d": {"calls": 4380, "input": 61_400_000, "output": 11_400_000}, "all": {"calls": 7010, "input": 94_600_000, "output": 17_500_000}},
                "claude": {"today": {"calls": 182, "input": 2_300_000, "output": 460_000}, "7d": {"calls": 1100, "input": 15_000_000, "output": 2_700_000}, "all": {"calls": 1600, "input": 21_000_000, "output": 3_800_000}},
            },
        },
        "by_day": [
            {"date": "2026-12-12", "calls": 1180, "input": 24_200_000, "output": 3_800_000},
            {"date": "2026-12-13", "calls": 1360, "input": 28_600_000, "output": 4_500_000},
            {"date": "2026-12-14", "calls": 1620, "input": 34_800_000, "output": 5_600_000},
            {"date": "2026-12-15", "calls": 1480, "input": 30_400_000, "output": 4_900_000},
            {"date": "2026-12-16", "calls": 1920, "input": 42_100_000, "output": 6_800_000},
            {"date": "2026-12-17", "calls": 1692, "input": 29_020_000, "output": 5_090_000},
            {"date": "2026-12-18", "calls": 1686, "input": 23_480_000, "output": 4_530_000},
        ],
        "by_model_7d": [
            {"model": "[antigravity] gemini-4-neon-medium", "calls": 3820, "input": 102_400_000, "output": 15_200_000},
            {"model": "[codex] gpt-6.3-astra", "calls": 3420, "input": 54_800_000, "output": 9_800_000},
            {"model": "[antigravity] gemini-4-neon-high", "calls": 1120, "input": 26_500_000, "output": 4_400_000},
            {"model": "[claude] claude-4.5-sonnet", "calls": 1100, "input": 15_000_000, "output": 2_700_000},
            {"model": "[antigravity] gemini-4-carbon-medium", "calls": 518, "input": 13_900_000, "output": 3_120_000},
        ],
        "by_quota_source": [
            {"source": "他山共享池", "members": ["吾愿"], "scopes": {"today": {"calls": 64, "input": 1_240_000, "output": 210_000}, "7d": {"calls": 298, "input": 6_400_000, "output": 1_120_000}, "all": {"calls": 510, "input": 11_200_000, "output": 1_960_000}}}
        ],
        "accounts": accounts,
    }


def build_demo_pet_summary() -> dict:
    return {
        "dashboard_url": "https://preview.tashan.ac.cn/quota/",
        "pet_prefs": dict(PET_PREFS),
        "member": {
            "display_name": "林知遥",
            "username": "linzhiyao",
            "status_text": "多尺度相分离模拟与论文复现",
            "today_input": 12_840_000,
            "today_output": 2_420_000,
            "today_cache": 298_000_000,
            "today_calls": 842,
            "today_human_min": 234,
            "today_ai_min": 396,
            "today_ai_only_min": 162,
            "today_human_turns": 148,
            "top_model": "[antigravity] gemini-4-neon-medium",
            "last_seen_sec_ago": 45,
        },
        "team": {
            "total_members": 4,
            "active_members_20m": 4,
            "today_total_tokens": 28_010_000,
            "active_list": [
                {"display_name": "林知遥", "username": "linzhiyao", "kind": "human", "status_text": "多尺度相分离模拟", "today_tokens": 15_260_000, "is_online": True},
                {"display_name": "苏晚星", "username": "suwanxing", "kind": "human", "status_text": "蛋白折叠可视化", "today_tokens": 7_060_000, "is_online": True},
                {"display_name": "陈明远", "username": "chenmingyuan", "kind": "human", "status_text": "文献知识图谱", "today_tokens": 4_240_000, "is_online": True},
                {"display_name": "吾愿", "username": "aup-wuyuan", "kind": "agent", "status_text": "7×24 社群协作", "today_tokens": 1_450_000, "is_online": True},
            ],
        },
        "quota": {"weekly_remaining_pct": 64, "five_hour_remaining_pct": 92},
    }


class DemoHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, code: int, obj: dict):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def send_file(self, p: Path):
        if not p.exists() or not p.is_file():
            self.send_response(404)
            self.end_headers()
            return
        data = p.read_bytes()
        ctype = mimetypes.guess_type(str(p))[0] or "application/octet-stream"
        if p.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        elif p.suffix == ".svg":
            ctype = "image/svg+xml"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/me":
            self.send_json(200, {
                "authenticated": True, "username": "linzhiyao",
                "display_name": "林知遥", "role": "member", "account_id": "linzhiyao"
            })
            return
        if path == "/api/dashboard":
            self.send_json(200, build_demo_dashboard())
            return
        if path == "/api/pet-summary":
            self.send_json(200, build_demo_pet_summary())
            return
        if path in ("/", "/dashboard"):
            self.send_file(ROOT / "index.html")
            return
        rel = path.lstrip("/")
        self.send_file(ROOT / rel)

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            body = {}
        if path == "/api/my/pet-prefs":
            if "name" in body:
                PET_PREFS["name"] = str(body["name"]).strip()[:14] or "他山之石"
            if "skin" in body:
                PET_PREFS["skin"] = str(body["skin"]).strip()
            if "visible" in body:
                PET_PREFS["visible"] = bool(body["visible"])
            PET_PREFS["updated_at"] = f"2026-12-18T22:20:{len(str(body))%59:02d}+08:00"
            self.send_json(200, {"ok": True, "pet_prefs": dict(PET_PREFS)})
            return
        self.send_json(200, {"ok": True})


def start_server(port: int = 18899) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer(("127.0.0.1", port), DemoHandler)
    return srv


if __name__ == "__main__":
    srv = start_server(18899)
    print("Demo server listening on http://127.0.0.1:18899")
    srv.serve_forever()
