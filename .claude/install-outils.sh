#!/usr/bin/env bash
# Réinstalle les programmes non versionnés dans ce dépôt (à lancer au début d'une nouvelle session).
set -e
cd "$(dirname "$0")/.."
pip install -q "earshot @ git+https://github.com/Leonxlnx/earshot"   # bruitages et ambiances (skill earshot)
pip install -q faster-whisper                                          # transcription mot à mot (faceless.py)
bash .claude/install-claude-motion.sh                                  # skill claude-motion (216 Mo)
