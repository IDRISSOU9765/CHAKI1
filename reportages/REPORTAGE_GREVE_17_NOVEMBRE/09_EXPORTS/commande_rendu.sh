#!/usr/bin/env bash
# Rendu du reportage (depuis faceless-video/). IMAGES = dossier des 10 illustrations + 08_carte.mp4.
python3 faceless.py --script ../reportages/REPORTAGE_GREVE_17_NOVEMBRE/02_SCRIPT_STORYBOARD/script_et_plan_images.txt \
  --audio "$VOIX" --timings ../reportages/REPORTAGE_GREVE_17_NOVEMBRE/08_SOUS_TITRES/timings_corriges.json \
  --broll "$IMAGES" --fit contain --tag "ILLUSTRATION IA" \
  --banner "GRÈVE CONTRE LA VIE CHÈRE | France · 17 nov. 2026 · Sources : syndicats, presse régionale" \
  --transition none --look none --no-auto-sfx --sfx-volume 0.35 --caption-y 0.69 --color "#FF4D5A" \
  --music "$MUSIQUE" --music-volume 0.10 --cut 3.5 --out greve_17_novembre.mp4
