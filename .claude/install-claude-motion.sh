#!/usr/bin/env bash
# Réinstalle le skill « claude-motion » (216 Mo, non versionné dans ce dépôt).
# Nécessite l'accès réseau à skills.sh et github.com (environnement « video-faceless »).
set -e
cd "$(dirname "$0")/.."
npx -y skills add hype-yolo/claude-motion-skill --skill claude-motion -y
mkdir -p .claude/skills
[ -e .claude/skills/claude-motion ] || cp -r .agents/skills/claude-motion .claude/skills/
