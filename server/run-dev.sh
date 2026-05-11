#!/bin/sh
set -eu

cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  rtk python3 -m venv .venv
fi

if [ ! -f .venv/.deps-installed ]; then
  rtk .venv/bin/pip install -U pip
  rtk .venv/bin/pip install -r requirements.txt
  touch .venv/.deps-installed
fi

rtk .venv/bin/python main.py
