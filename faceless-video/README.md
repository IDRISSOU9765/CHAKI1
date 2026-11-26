# Générateur de vidéos « faceless » (TikTok / Reels / Shorts)

Crée automatiquement une vidéo verticale 1080×1920 dans le style « actu / mystère » :

- voix off (la vôtre, ou une voix de synthèse pour tester) ;
- sous-titres de 1 à 3 mots au centre, blanc gras, contour noir, effet « pop » ;
- un **mot-clé en couleur** dans chaque sous-titre (vert fluo par défaut) ;
- changement de plan toutes les ~3 s, calé sur le début d'un sous-titre ;
- zoom lent automatique sur les photos ;
- logo rond en haut à droite, pseudo discret, musique de fond qui baisse quand la voix parle.

## Prérequis

- `ffmpeg` (avec libass) et Python 3
- Optionnel : `pip install faster-whisper` pour une synchro mot à mot exacte
  (le modèle se télécharge depuis huggingface.co au premier lancement).
  Sans Whisper, le script répartit le texte sur la voix en détectant les silences.
- Optionnel : `espeak-ng` (voix de test), `fonts-noto-color-emoji` + `pillow` (emojis et stickers).

## Utilisation

```bash
python3 faceless.py \
  --script script.txt \        # le texte lu (mettez *mot* pour forcer la couleur)
  --audio voix.mp3 \           # votre voix off (sinon voix de synthèse)
  --broll clips/ \             # vos vidéos/photos, utilisées dans l'ordre (01_, 02_, …)
  --logo logo.png \
  --handle "@moncompte" \
  --music musique.mp3 \
  --out video.mp4
```

Fichiers produits : `video.mp4`, `video.srt` (sous-titres) et `video_timings.json`.

## Emojis, stickers et effets sonores dans le script

Placez-les **juste après le mot** au moment duquel ils doivent apparaître :

```text
{boom} Le 12 novembre, un pilote a filmé un objet lumineux 🛸 au-dessus de l'océan.
{sticker:breaking.png} L'armée a refusé de commenter 🤫. Dites-le en commentaire 👇
```

| Dans le texte | Résultat |
|---|---|
| `🛸` (n'importe quel emoji) | emoji animé (apparition « pop » + balancement) au-dessus du sous-titre |
| `{sticker:fichier.png}` | sticker du dossier `--stickers` (PNG/WebP transparent ou GIF animé) |
| `{boom}` | impact grave + **tremblement de l'image** |
| `{whoosh}` `{pop}` `{ding}` `{glitch}` `{tick}` | effets sonores intégrés (générés, libres de droits) |
| `{monson}` | votre fichier `monson.mp3` du dossier `--sfx-dir` |
| `{img:macron.jpg}` | **avant** une phrase : affiche cette image du dossier `--broll` à partir du mot suivant (`{img:a.jpg,b.jpg}` alterne les deux) |

Automatiquement (désactivable avec `--no-auto-sfx`) : un *whoosh* à chaque changement
de plan et un *pop* à chaque emoji/sticker. Avec `--auto-emoji`, des emojis sont ajoutés
selon les mots-clés (ovni 🛸, armée 🪖, argent 💰, secret 🤫…).

## Effets visuels

| Option | Choix |
|---|---|
| `--transition` | `mix` (défaut : alterne les effets), `punch` (zoom d'impact), `flash` (flash blanc), `slide` (glissé), `none` |
| `--look` | `cinema` (défaut : contraste, vignette, grain), `vif`, `sombre`, `retro`, `none` |

## Synchro exacte avec Whisper

Avec `faster-whisper` et l'accès à huggingface.co, les sous-titres sont calés mot à mot
sur la voix. Si le téléchargement du modèle échoue derrière un proxy, lancez avec
`HF_HUB_DISABLE_XET=1`. Sans Whisper, l'alignement se fait phrase par phrase sur les
pauses de la voix (il faut alors que le texte fourni soit exactement celui qui est lu).

### Corriger un sous-titre mal calé

Ouvrez `video_timings.json`, modifiez `start` / `end` ou le texte d'un mot, mettez
`"forced": true` sur le mot à colorer, puis relancez avec `--timings video_timings.json`.

### Options utiles

| Option | Effet |
|---|---|
| `--color "#FFD400"` | couleur du mot-clé |
| `--uppercase` | sous-titres en majuscules |
| `--caption-y 0.65` | descendre les sous-titres (0 = haut, 1 = bas) |
| `--font-size 80` | taille du texte |
| `--cut 2.5` | plans plus courts / plus nerveux |
| `--shuffle` | mélanger l'ordre des plans |
| `--music-volume 0.25` | volume de la musique |
| `--whisper-model medium` | synchro plus précise (plus lent) |

## Conseils pour se rapprocher de la référence

1. Script de 150 à 300 mots, une accroche choc dans la première phrase, une question à la fin.
2. Un plan par idée : préparez ~1 média pour 3 s de voix (40 médias pour 2 min).
3. Utilisez des images libres de droits (Pexels, Pixabay) ou générées par IA, et votre propre logo.

Police : Montserrat ExtraBold, licence SIL Open Font License (voir `fonts/OFL-LICENSE.txt`).

## Images libres de droits : Openverse

`openverse.py` cherche des images sous licence Creative Commons / domaine public sur Openverse,
les télécharge et écrit pour chacune la mention de crédit (auteur, licence, lien) dans `CREDITS.md`.

```bash
python3 openverse.py "Assemblée nationale" --n 8 --out medias/            # usage commercial + modification autorisés
python3 openverse.py "port du Havre" --source wikimedia --orientation vertical --list
```

Réseau requis : api.openverse.org, upload.wikimedia.org, live.staticflickr.com.
Sans compte, l'API limite le nombre de requêtes ; avec une clé, exporter `OPENVERSE_TOKEN`.
Toujours vérifier la page source de l'image avant publication.
