#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BIN="$SCRIPT_DIR/mac/TashanPet"
SRC="$SCRIPT_DIR/mac/TashanPet.swift"

if [[ ! -x "$BIN" || "$SRC" -nt "$BIN" ]]; then
  echo "Building 他山之石桌宠 (macOS native)..."
  swiftc -O -framework Cocoa -framework WebKit "$SRC" -o "$BIN"
fi

# Kill existing instance if running
pkill -f "$BIN" 2>/dev/null || true

export TASHAN_PET_DIR="$SCRIPT_DIR"
nohup "$BIN" >/tmp/tashan-pet.log 2>&1 &
echo "他山之石桌宠已启动！(PID $!)"
echo "提示：拖动小玉石可移动位置，单击互动，双击或点左下角图标展开迷你协作看板。"
