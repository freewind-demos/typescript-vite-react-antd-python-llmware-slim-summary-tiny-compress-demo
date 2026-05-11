#!/bin/sh
set -eu

# 先同步 Node 依赖。
rtk pnpm install

# 再准备 Python 虚拟环境与依赖。
cd server

if [ ! -d .venv ]; then
  rtk python3 -m venv .venv
fi

rtk .venv/bin/pip install -U pip
rtk .venv/bin/pip install -r requirements.txt
