#!/usr/bin/env python3
"""
Générateur de vidéos verticales « faceless » (style TikTok / Reels / Shorts).

Entrées : un texte (script), une voix off (ou voix de synthèse), un dossier
d'images/vidéos (B-roll), un logo optionnel et une musique optionnelle.
Sortie  : un MP4 1080x1920 avec sous-titres mot à mot, mot-clé en couleur,
          changement de plan toutes les ~3 s, logo rond en haut à droite,
          effets visuels, effets sonores, emojis et stickers.

Dans le script, juste APRÈS un mot :
    🛸                  -> emoji animé quand ce mot est prononcé
    {boom} {whoosh} {pop} {ding} {glitch}  -> effet sonore (ou le nom d'un fichier de --sfx-dir)
    {sticker:alien.png} -> sticker (fichier de --stickers)
    *mot*               -> force la couleur sur ce mot

Exemple :
    python3 faceless.py --script script.txt --audio voix.mp3 \
        --broll clips/ --logo logo.png --music musique.mp3 --out video.mp4
"""
import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS_DIR = os.path.join(HERE, "fonts")
FONT_FILE = os.path.join(FONTS_DIR, "Montserrat_800ExtraBold.ttf")
FONT_NAME = "Montserrat ExtraBold"
EMOJI_FONTS = ["/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
               "/System/Library/Fonts/Apple Color Emoji.ttc"]

W, H, FPS = 1080, 1920, 30
OPTS = {"fit": "cover", "tag": "", "tag_skip": ()}  # réglés depuis la ligne de commande
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
STICKER_EXT = {".png", ".webp", ".gif"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}

STOPWORDS = set("""
le la les un une des de du d l au aux et ou mais donc or ni car que qu qui quoi
dont où ce cet cette ces se sa son ses mon ma mes ton ta tes notre nos votre vos
leur leurs il ils elle elles on nous vous je j tu me m te t lui y en ne n pas plus
est sont été être a ai as avait avoir ont fait faire très tout tous toute toutes
dans sur sous par pour avec sans chez entre vers comme si aussi bien même encore
déjà alors puis ça cela ceci c s là ici quand comment pourquoi cest
était étaient sera seront serait avaient aura auraient peut peuvent doit dit dire
très trop peu beaucoup chaque autre autres après avant pendant depuis selon
the a an of to and or in on at is are was were be it this that for with
""".split())

# Emojis ajoutés automatiquement (--auto-emoji) quand le mot-clé commence par…
AUTO_EMOJI = [
    ("ovni", "🛸"), ("soucoupe", "🛸"), ("extraterrestre", "👽"), ("alien", "👽"),
    ("armée", "🪖"), ("militaire", "🪖"), ("soldat", "🪖"), ("avion", "✈️"), ("pilote", "✈️"),
    ("argent", "💰"), ("million", "💰"), ("milliard", "💰"), ("euro", "💶"), ("dollar", "💵"),
    ("mort", "💀"), ("tué", "💀"), ("feu", "🔥"), ("incendie", "🔥"), ("police", "🚔"),
    ("secret", "🤫"), ("choc", "😱"), ("choquant", "😱"), ("incroyable", "🤯"), ("mystère", "❓"),
    ("mystérieu", "❓"), ("peur", "😨"), ("terre", "🌍"), ("planète", "🌍"), ("monde", "🌍"),
    ("espace", "🚀"), ("astronaute", "🧑‍🚀"), ("nasa", "🚀"), ("fusée", "🚀"), ("océan", "🌊"),
    ("mer", "🌊"), ("téléphone", "📱"), ("vidéo", "🎥"), ("film", "🎥"), ("record", "🏆"),
    ("amour", "❤️"), ("football", "⚽"), ("danger", "⚠️"), ("alerte", "🚨"), ("urgence", "🚨"),
    ("guerre", "💥"), ("explosion", "💥"), ("bombe", "💣"), ("eau", "💧"), ("heure", "⏰"),
    ("nuit", "🌙"), ("soleil", "☀️"), ("pluie", "🌧️"), ("enfant", "👶"), ("hôpital", "🏥"),
    ("médecin", "🩺"), ("robot", "🤖"), ("intelligence", "🤖"), ("idée", "💡"),
    ("commentaire", "💬"), ("question", "❓"), ("vrai", "✅"), ("faux", "❌"),
    ("président", "🏛️"), ("gouvernement", "🏛️"), ("france", "🇫🇷"), ("lumi", "💡"),
    ("drone", "🛰️"), ("satellite", "🛰️"), ("caméra", "📸"), ("photo", "📸"), ("filmé", "🎥"),
]

EMOJI_RE = re.compile(
    "(?:[\U0001F1E6-\U0001F1FF]{2})|"
    "(?:[\U0001F300-\U0001FAFF☀-➿⬀-⯿⌀-⏿←-⇿]"
    "[️\U0001F3FB-\U0001F3FF]?(?:‍[\U0001F300-\U0001FAFF☀-➿][️]?)*)")
TAG_RE = re.compile(r"\{([^{}]+)\}")


# --------------------------------------------------------------------------- #
# Utilitaires
# --------------------------------------------------------------------------- #
def run(cmd):
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        sys.stderr.write("\nCommande échouée : " + " ".join(cmd)[:2000] + "\n" + res.stderr[-3000:] + "\n")
        sys.exit(1)
    return res


def media_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def hex_to_ass(color):
    c = color.lstrip("#")
    return f"&H00{c[4:6]}{c[2:4]}{c[0:2]}&".upper()


def norm(word):
    w = unicodedata.normalize("NFC", word.lower())
    return re.sub(r"[^\w']", "", w)


def core(word):
    return norm(word).split("'")[-1]


# --------------------------------------------------------------------------- #
# Script : mots, mots-clés forcés, emojis, effets sonores, stickers
# --------------------------------------------------------------------------- #
def parse_script(text):
    """Retourne (mots, événements). Chaque événement est rattaché au mot qui le précède."""
    words, events = [], []
    text = TAG_RE.sub(lambda m: " {" + m.group(1).strip().replace(" ", "") + "} ", text)
    text = EMOJI_RE.sub(lambda m: " " + m.group(0) + " ", text)
    for raw in text.split():
        anchor = max(0, len(words) - 1)
        tag = TAG_RE.fullmatch(raw)
        if tag:
            body = tag.group(1)
            if body.lower().startswith("img:"):  # image à partir du mot SUIVANT
                files = [f.strip() for f in body.split(":", 1)[1].split(",") if f.strip()]
                events.append({"type": "img", "value": files, "word": len(words)})
            elif body.lower().startswith("sticker:"):
                events.append({"type": "sticker", "value": body.split(":", 1)[1], "word": anchor})
            else:
                events.append({"type": "sfx", "value": body.split(":", 1)[-1].lower(), "word": anchor})
            continue
        if EMOJI_RE.fullmatch(raw):
            events.append({"type": "emoji", "value": raw, "word": anchor})
            continue
        forced = "*" in raw
        raw = raw.replace("*", "")
        pause = 2.0 if re.search(r"[.!?…]+[\"»)]*$", raw) else (1.0 if re.search(r"[,;:]+[\"»)]*$", raw) else 0.0)
        display = re.sub(r"^[\"«(]+|[\"»).,;:!?…]+$", "", raw)
        if display:
            words.append({"text": display, "forced": forced, "pause": pause})
        elif pause and words:
            words[-1]["pause"] = max(words[-1]["pause"], pause)
    return words, events


def spoken_text(text):
    """Texte à faire lire par la voix de synthèse (sans emojis ni balises)."""
    return EMOJI_RE.sub(" ", TAG_RE.sub(" ", text)).replace("*", "")


# --------------------------------------------------------------------------- #
# Voix
# --------------------------------------------------------------------------- #
def tts_espeak(text, out_wav, voice="fr", speed=165):
    run(["espeak-ng", "-v", voice, "-s", str(speed), "-w", out_wav, spoken_text(text)])


# --------------------------------------------------------------------------- #
# Synchronisation mot à mot
# --------------------------------------------------------------------------- #
def whisper_words(audio, model_size, language):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("  faster-whisper non installé -> synchronisation approximative.")
        return None
    try:
        model = WhisperModel(model_size, device="cpu", compute_type="int8")
    except Exception as e:
        print(f"  Modèle Whisper « {model_size} » indisponible ({type(e).__name__}) "
              "-> synchronisation approximative.")
        return None
    import numpy as np
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", audio, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         stdout=subprocess.PIPE).stdout
    samples = np.frombuffer(pcm, dtype=np.float32)
    segments, _ = model.transcribe(samples, language=language, word_timestamps=True, vad_filter=True)
    words = []
    for seg in segments:
        for w in seg.words or []:
            if words and w.word[:1] not in (" ", "") and not w.word.startswith(("«", "\"")):
                # suite du mot précédent (ex. « l » + « 'Ukraine », « Faut » + « -il »)
                prev = words[-1]
                t = w.word.strip()
                pause = 2.0 if re.search(r"[.!?…]$", t) else (1.0 if re.search(r"[,;:]$", t) else 0.0)
                prev["text"] += re.sub(r"[\"»).,;:!?…]+$", "", t)
                prev["end"], prev["pause"] = float(w.end), max(prev["pause"], pause)
                continue
            t = w.word.strip()
            pause = 2.0 if re.search(r"[.!?…]$", t) else (1.0 if re.search(r"[,;:]$", t) else 0.0)
            t = re.sub(r"^[\"«(]+|[\"»).,;:!?…]+$", "", t)
            if t:
                words.append({"text": t, "start": float(w.start), "end": float(w.end), "forced": False, "pause": pause})
    return words


def speech_intervals(audio, total):
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", audio, "-af", "silencedetect=noise=-35dB:d=0.18", "-f", "null", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", res.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", res.stderr)]
    silences = list(zip(starts, ends + [total] * (len(starts) - len(ends))))
    speech, cur = [], 0.0
    for s, e in silences:
        if s - cur > 0.05:
            speech.append((cur, s))
        cur = e
    if total - cur > 0.05:
        speech.append((cur, total))
    return speech or [(0.0, total)]


def approx_align(words, audio):
    total = media_duration(audio)
    speech = speech_intervals(audio, total)
    speech_len = sum(e - s for s, e in speech)
    weights = [max(2, len(norm(w["text"]))) + 1 for w in words]
    wsum = float(sum(weights))

    def to_real(t):
        for s, e in speech:
            if t <= (e - s):
                return s + t
            t -= (e - s)
        return speech[-1][1]

    acc = 0.0
    for w, wt in zip(words, weights):
        a = acc / wsum * speech_len
        acc += wt
        b = acc / wsum * speech_len
        w["start"], w["end"] = to_real(a), to_real(b - 1e-3)
    return words


def align_dp(words, audio):
    """Alignement par phrases : chaque ponctuation est calée sur une pause réelle de la voix
    (programmation dynamique), puis les mots sont répartis à l'intérieur de chaque phrase.
    Retourne (mots horodatés, coût) — un coût faible = texte et voix concordent bien."""
    import math
    total = media_duration(audio)
    res = subprocess.run(["ffmpeg", "-hide_banner", "-i", audio, "-af", "silencedetect=noise=-32dB:d=0.12",
                          "-f", "null", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", res.stderr)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", res.stderr)]
    sil = [(s, e) for s, e in zip(st, en + [total] * (len(st) - len(en)))]
    t0 = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    t1 = sil[-1][0] if sil and sil[-1][1] >= total - 0.05 else total
    gaps = [(s, e) for s, e in sil if s > t0 + 0.05 and e < t1 - 0.05]

    # phrases = suites de mots terminées par une ponctuation
    phrases, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if w["pause"] >= 2 or i == len(words) - 1:
            phrases.append(cur)
            cur = []
    wts = [max(2, len(norm(w["text"]))) + 1 for w in words]
    pch = [sum(wts[i] for i in p) for p in phrases]

    def speech_in(a, b):
        return (b - a) - sum(max(0, min(e, b) - max(s, a)) for s, e in gaps)

    rate = speech_in(t0, t1) / sum(pch)
    P, G = len(phrases), len(gaps)
    INF = float("inf")
    # cost[p][g] : meilleur coût en finissant la phrase p sur la pause g (g = G -> fin de l'audio)
    bounds = [(s, e) for s, e in gaps] + [(t1, t1)]
    cost = [[INF] * (G + 1) for _ in range(P)]
    back = [[-1] * (G + 1) for _ in range(P)]

    def c(p, a, b, g):
        d = speech_in(a, b)
        if d <= 0.05:
            return INF
        strong = 1.0
        gl = bounds[g][1] - bounds[g][0] if g < G else 0.6
        return math.log(d / (pch[p] * rate)) ** 2 - 0.15 * strong * min(gl, 0.6)

    for g in range(G + 1):
        cost[0][g] = c(0, t0, bounds[g][0], g)
    for p in range(1, P):
        for g in range(p, G + 1):
            best, arg = INF, -1
            for h in range(p - 1, g):
                if cost[p - 1][h] < INF:
                    v = cost[p - 1][h] + c(p, bounds[h][1], bounds[g][0], g)
                    if v < best:
                        best, arg = v, h
            cost[p][g], back[p][g] = best, arg
    g, ends = G, []
    if cost[P - 1][G] == INF:
        return approx_align(words, audio), INF
    for p in range(P - 1, -1, -1):
        ends.append(g)
        g = back[p][g]
    ends.reverse()
    start = t0
    for p, g in zip(range(P), ends):
        stop = bounds[g][0]
        inner = [(s, e) for s, e in gaps if s >= start and e <= stop]
        segs, cur_t = [], start
        for s, e in inner:
            segs.append((cur_t, s))
            cur_t = e
        segs.append((cur_t, stop))
        L = sum(b - a for a, b in segs)
        tot_w = float(sum(wts[i] for i in phrases[p]))

        def real(x):
            for a, b in segs:
                if x <= b - a:
                    return a + x
                x -= b - a
            return segs[-1][1]
        acc = 0.0
        for i in phrases[p]:
            words[i]["start"] = real(acc / tot_w * L)
            acc += wts[i]
            words[i]["end"] = real(acc / tot_w * L - 1e-3)
        start = bounds[g][1]
    return words, cost[P - 1][G] / P


def map_script_to_spoken(script_words, words):
    """Index mot du script -> index mot reconnu (appariement séquentiel tolérant)."""
    mapping, j = {}, 0
    for i, sw in enumerate(script_words):
        target = norm(sw["text"])
        for k in range(j, min(j + 6, len(words))):
            if norm(words[k]["text"]) == target:
                j = k
                break
        else:
            j = min(len(words) - 1, round(i * len(words) / max(1, len(script_words))))
        mapping[i] = j
        if sw["forced"]:
            words[j]["forced"] = True
    return mapping


# --------------------------------------------------------------------------- #
# Sous-titres
# --------------------------------------------------------------------------- #
def make_chunks(words, max_words=3, max_chars=18):
    chunks, cur = [], []
    for i, w in enumerate(words):
        w["i"] = i
        if cur:
            text_len = len(" ".join(x["text"] for x in cur + [w]))
            gap = w["start"] - cur[-1]["end"]
            if len(cur) >= max_words or text_len > max_chars or gap > 0.35 or cur[-1]["pause"] > 0:
                chunks.append(cur)
                cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    out = []
    for i, c in enumerate(chunks):
        start = c[0]["start"]
        nxt = chunks[i + 1][0]["start"] if i + 1 < len(chunks) else c[-1]["end"] + 0.4
        end = min(nxt, c[-1]["end"] + 0.6)
        idx = [k for k, w in enumerate(c) if w["forced"]]
        if not idx:
            cands = [(len(core(w["text"])), k) for k, w in enumerate(c)
                     if core(w["text"]) not in STOPWORDS and len(core(w["text"])) >= 4]
            idx = [max(cands)[1]] if cands else []
        out.append({"words": [w["text"] for w in c], "ids": [w["i"] for w in c], "hl": idx,
                    "start": start, "end": max(end, start + 0.2)})
    return out


def ass_time(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def write_ass(chunks, path, color, size, y_frac, uppercase):
    hl = hex_to_ass(color)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{FONT_NAME},{size},&H00FFFFFF&,&H00FFFFFF&,&H00000000&,&H80000000&,0,0,0,0,100,100,0,0,1,6,3,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    y = int(H * y_frac)
    lines = []
    for c in chunks:
        parts = []
        for k, w in enumerate(c["words"]):
            w = (w.upper() if uppercase else w).replace("{", "(").replace("}", ")")
            parts.append(f"{{\\c{hl}}}{w}{{\\c&H00FFFFFF&}}" if k in c["hl"] else w)
        anim = f"{{\\pos({W // 2},{y})\\fscx75\\fscy75\\t(0,90,\\fscx105\\fscy105)\\t(90,150,\\fscx100\\fscy100)}}"
        lines.append(f"Dialogue: 0,{ass_time(c['start'])},{ass_time(c['end'])},Cap,,0,0,0,,{anim}{' '.join(parts)}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(lines) + "\n")


def write_srt(chunks, path):
    def ts(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    with open(path, "w", encoding="utf-8") as f:
        for i, c in enumerate(chunks, 1):
            f.write(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n{' '.join(c['words'])}\n\n")


# --------------------------------------------------------------------------- #
# Effets sonores (générés, aucune banque de sons nécessaire)
# --------------------------------------------------------------------------- #
SFX_SYNTH = {
    "whoosh": ("aevalsrc='0.9*(random(0)*2-1)*pow(sin(PI*t/0.45),2)':d=0.45:s=44100",
               "bandpass=f=1800:width_type=o:w=2.5,highpass=f=300,volume=1.6"),
    "pop": ("aevalsrc='sin(2*PI*(500*t+4000*t*t))*exp(-28*t)':d=0.18:s=44100", "volume=0.9"),
    "boom": ("aevalsrc='sin(2*PI*(70*t-12*t*t))*exp(-3.5*t)+0.5*(random(0)*2-1)*exp(-18*t)':d=1.4:s=44100",
             "lowpass=f=500,volume=2.2"),
    "ding": ("aevalsrc='0.6*sin(2*PI*1318*t)*exp(-4*t)+0.3*sin(2*PI*2637*t)*exp(-6*t)':d=1.2:s=44100",
             "volume=0.8"),
    "glitch": ("aevalsrc='sgn(sin(2*PI*(220+880*floor(mod(t*25,4)))*t))*0.4*lt(mod(t,0.08),0.05)':d=0.35:s=44100",
               "volume=0.7"),
    "tick": ("aevalsrc='(random(0)*2-1)*exp(-120*mod(t,0.5))':d=1.0:s=44100", "highpass=f=2000,volume=0.8"),
}


def sfx_file(name, tmp, sfx_dir, cache):
    if name in cache:
        return cache[name]
    path = None
    if sfx_dir and os.path.isdir(sfx_dir):
        for f in os.listdir(sfx_dir):
            if os.path.splitext(f)[0].lower() == name and os.path.splitext(f)[1].lower() in AUDIO_EXT:
                path = os.path.join(sfx_dir, f)
    if path is None and name in SFX_SYNTH:
        src, af = SFX_SYNTH[name]
        path = os.path.join(tmp, f"sfx_{name}.wav")
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", src, "-af", f"{af},aformat=channel_layouts=stereo", path])
    if path is None:
        print(f"  effet sonore « {name} » introuvable (ignoré)")
    cache[name] = path
    return path


# --------------------------------------------------------------------------- #
# Emojis et stickers
# --------------------------------------------------------------------------- #
def render_emoji(emoji, out, size):
    from PIL import Image, ImageDraw, ImageFont
    font_path = next((p for p in EMOJI_FONTS if os.path.exists(p)), None)
    if not font_path:
        return False
    font = ImageFont.truetype(font_path, 109)
    im = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20, 20), emoji, font=font, embedded_color=True)
    bbox = im.getbbox()
    if not bbox:
        return False
    im = im.crop(bbox)
    scale = size / max(im.size)
    im = im.resize((max(2, int(im.width * scale)), max(2, int(im.height * scale))), Image.LANCZOS)
    im.save(out)
    return True


def build_overlays(events, words, chunks, a, tmp):
    """Transforme les événements emoji/sticker en liste d'incrustations horodatées."""
    overlays, emoji_cache = [], {}
    ytxt = int(H * a.caption_y)
    sticker_spots = [(int(W * 0.27), int(H * 0.25)), (int(W * 0.73), int(H * 0.28)),
                     (int(W * 0.30), int(H * 0.72)), (int(W * 0.70), int(H * 0.70))]
    n_st = 0
    for ev in events:
        t = words[ev["word"]]["start"]
        if ev["type"] == "emoji":
            if ev["value"] not in emoji_cache:
                p = os.path.join(tmp, f"emoji_{len(emoji_cache)}.png")
                emoji_cache[ev["value"]] = p if render_emoji(ev["value"], p, a.emoji_size) else None
            if emoji_cache[ev["value"]]:
                overlays.append({"file": emoji_cache[ev["value"]], "t": t, "dur": 1.3,
                                 "x": W // 2, "y": ytxt - 60 - a.emoji_size // 2, "size": a.emoji_size})
        elif ev["type"] == "sticker":
            path = ev["value"] if os.path.isabs(ev["value"]) else os.path.join(a.stickers or ".", ev["value"])
            if not os.path.exists(path):
                print(f"  sticker « {ev['value']} » introuvable (ignoré)")
                continue
            x, y = sticker_spots[n_st % len(sticker_spots)]
            n_st += 1
            overlays.append({"file": path, "t": t, "dur": 2.0, "x": x, "y": y, "size": a.sticker_size})
    return overlays


def animate_overlay(src, dur, size, out_dir):
    """Pré-calcule l'animation (pop d'apparition, balancement, disparition) en images PNG."""
    import math
    from PIL import Image, ImageSequence
    os.makedirs(out_dir, exist_ok=True)
    img = Image.open(src)
    frames_src = [f.convert("RGBA") for f in ImageSequence.Iterator(img)] or [img.convert("RGBA")]
    frame_ms = img.info.get("duration", 100) or 100
    canvas = int(size * 1.6)
    n = max(1, int(dur * FPS))
    for i in range(n):
        t = i / FPS
        base = frames_src[int(t * 1000 / frame_ms) % len(frames_src)]
        k = min(1.0, t / 0.12) * (1 + 0.18 * math.sin(math.pi * min(1.0, t / 0.3)))
        s = max(4, int(size * k))
        ratio = s / max(base.size)
        im = base.resize((max(2, int(base.width * ratio)), max(2, int(base.height * ratio))), Image.LANCZOS)
        im = im.rotate(6 * math.sin(2 * math.pi * 1.3 * t), resample=Image.BICUBIC, expand=True)
        if t > dur - 0.2:
            a = im.getchannel("A").point(lambda v, f=max(0.0, (dur - t) / 0.2): int(v * f))
            im.putalpha(a)
        frame = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
        frame.alpha_composite(im, ((canvas - im.width) // 2, (canvas - im.height) // 2))
        frame.save(os.path.join(out_dir, f"{i:04d}.png"))
    return os.path.join(out_dir, "%04d.png")


def auto_emoji_events(chunks, words, min_gap=3.5):
    events, last = [], -99.0
    for c in chunks:
        for k in c["hl"]:
            w = core(c["words"][k])
            emo = next((e for key, e in AUTO_EMOJI if w.startswith(key)), None)
            idx = c["ids"][k]
            if emo and words[idx]["start"] - last >= min_gap:
                events.append({"type": "emoji", "value": emo, "word": idx})
                last = words[idx]["start"]
    return events


# --------------------------------------------------------------------------- #
# Montage des plans (B-roll) + transitions
# --------------------------------------------------------------------------- #
def cut_points(chunks, total, cut_len, forced=()):
    """Coupe sur le début d'un sous-titre toutes les ~cut_len s, et obligatoirement aux
    instants `forced` (changements d'image demandés dans le script)."""
    forced = sorted(t for t in forced if 0.3 < t < total - 0.3)
    cuts, last = [0.0], 0.0
    for c in chunks:
        while forced and forced[0] <= c["start"] + 1e-6:
            f = forced.pop(0)
            if f - last > 0.4:
                cuts.append(f)
                last = f
        nxt = forced[0] if forced else total
        if c["start"] - last >= cut_len * 0.85 and nxt - c["start"] >= cut_len * 0.5:
            cuts.append(c["start"])
            last = c["start"]
    for f in forced:
        if f - last > 0.4:
            cuts.append(f)
            last = f
    if total - cuts[-1] < cut_len * 0.4 and len(cuts) > 1:
        cuts.pop()
    cuts.append(total)
    return list(zip(cuts[:-1], cuts[1:]))


def transition_filter(kind, idx):
    if idx == 0 or kind == "none":
        return ""
    if kind == "mix":
        kind = ["punch", "flash", "punch", "slide"][idx % 4]
    if kind == "punch":  # zoom d'impact qui se relâche
        z = "(1+0.18*max(0\\,1-t/0.28))"
        return f",scale=w='{W}*{z}':h='{H}*{z}':eval=frame,crop={W}:{H}"
    if kind == "flash":
        return ",fade=in:st=0:d=0.18:color=white"
    if kind == "slide":  # entrée rapide par la droite
        return f",pad={W * 2}:{H}:0:0:black,crop={W}:{H}:x='max(0\\,{W}*(1-t/0.2))':y=0"
    return ""


def render_segment(src, dur, offset, out, idx, transition):
    frames = max(1, int(round(dur * FPS)))
    trans = transition_filter(transition, idx)
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
    if src is None:
        hue = (idx * 47) % 360
        run(["ffmpeg", "-y", "-f", "lavfi", "-i",
             f"gradients=s={W}x{H}:c0=0x0b1026:c1=0x3a1c71:x0=0:y0=0:x1={W}:y1={H}:speed=0.02:d={dur}:r={FPS}",
             "-vf", f"hue=h={hue}{trans},format=yuv420p", "-frames:v", str(frames), *enc, out])
        return
    ext = os.path.splitext(src)[1].lower()
    tag = ""
    if OPTS["tag"] and ext in IMAGE_EXT and os.path.basename(src) not in OPTS["tag_skip"]:
        txt = OPTS["tag"].replace(":", "\\:").replace("'", "\\'")
        tag = (f",drawbox=x=40:y=150:w={34 + len(OPTS['tag']) * 21}:h=58:color=0x08142B@0.85:t=fill,"
               f"drawbox=x=40:y=150:w=8:h=58:color=0xE63946:t=fill,"
               f"drawtext=fontfile='{FONT_FILE}':text='{txt}':fontsize=30:fontcolor=white:x=62:y=165")
    if ext in IMAGE_EXT and OPTS["fit"] == "contain":
        # image entière (jamais déformée ni rognée) sur un fond flouté de la même image
        fw = W - 60
        z = f"(1+0.05*t/{dur:.3f})" if idx % 2 == 0 else f"(1.05-0.05*t/{dur:.3f})"
        fc = (f"[0:v]split=2[a][b];"
              f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:2,"
              f"eq=brightness=-0.18:saturation=0.8[bg];"
              f"[b]scale={fw}:-2:flags=lanczos,scale=w='{fw}*{z}':h=-2:eval=frame:flags=bicubic[fg];"
              f"[bg][fg]overlay=x='(W-w)/2':y='{int(H * 0.40)}-h/2':shortest=1,setsar=1{tag}{trans},format=yuv420p[v]")
        run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", src, "-filter_complex", fc,
             "-map", "[v]", "-frames:v", str(frames), *enc, out])
        return
    if ext in IMAGE_EXT:
        motion = idx % 4
        if motion in (1, 3):  # panoramique horizontal lent (montre toute la largeur de la photo)
            sx = f"(iw-ow)*t/{dur:.3f}" if motion == 1 else f"(iw-ow)*(1-t/{dur:.3f})"
            vf = (f"scale=-2:{int(H * 1.08)},scale='max(iw\\,{int(W * 1.25)})':-2,"
                  f"crop={W}:{H}:x='{sx}':y='(ih-oh)/2',setsar=1{tag}{trans},format=yuv420p")
        else:  # zoom avant / arrière (effet Ken Burns)
            z = f"1+0.12*on/{frames}" if motion == 0 else f"1.12-0.12*on/{frames}"
            vf = (f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
                  f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},"
                  f"setsar=1{tag}{trans},format=yuv420p")
        run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", src, "-vf", vf,
             "-frames:v", str(frames), *enc, out])
    else:
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}{trans},format=yuv420p"
        run(["ffmpeg", "-y", "-stream_loop", "-1", "-ss", f"{offset:.3f}", "-i", src,
             "-vf", vf, "-an", "-frames:v", str(frames), *enc, out])


def build_broll(media, segments, tmp, shuffle, transition, img_plan=()):
    files = list(media)
    if shuffle:
        random.shuffle(files)
    use_count = {}
    offsets = {f: 0.0 for f in files}
    durs = {f: media_duration(f) for f in files if os.path.splitext(f)[1].lower() in VIDEO_EXT}
    parts = []
    for i, (a, b) in enumerate(segments):
        dur = b - a
        src = files[i % len(files)] if files else None
        current = [p for t, p in img_plan if t <= a + 0.05]
        if current:  # image(s) imposée(s) par le script, en alternance
            lst = current[-1]
            k = use_count.get(id(lst), 0)
            use_count[id(lst)] = k + 1
            src = lst[k % len(lst)]
        off = 0.0
        if src in durs:
            off = offsets[src]
            if durs[src] and off + dur > durs[src]:
                # plus assez de vidéo : on cale le plan sur la fin du clip plutôt que de repartir au début
                off = max(0.0, durs[src] - dur) if off < durs[src] - 0.05 else 0.0
            offsets[src] = off + dur
        out = os.path.join(tmp, f"seg_{i:04d}.mp4")
        print(f"  plan {i + 1}/{len(segments)}  {dur:4.1f}s  {os.path.basename(src) if src else '(fond)'}")
        render_segment(src, dur, off, out, i, transition)
        parts.append(out)
    lst = os.path.join(tmp, "concat.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    base = os.path.join(tmp, "base.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", base])
    return base


# --------------------------------------------------------------------------- #
# Assemblage final
# --------------------------------------------------------------------------- #
LOOKS = {
    "none": "",
    "cinema": "eq=contrast=1.10:saturation=1.20:brightness=-0.02,vignette=PI/4.5,noise=alls=6:allf=t",
    "vif": "eq=contrast=1.08:saturation=1.45,unsharp=5:5:0.6",
    "sombre": "eq=contrast=1.18:saturation=0.85:brightness=-0.06,vignette=PI/3.5,noise=alls=8:allf=t",
    "retro": "curves=preset=vintage,vignette=PI/4,noise=alls=12:allf=t",
}


def ff_escape(path):
    return path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def final_mix(base, voice, ass, out, total, a, overlays, sfx_events, shake_times):
    inputs = ["-i", base, "-i", voice]
    fc, n = [], 2
    vf = []
    if LOOKS.get(a.look):
        vf.append(LOOKS[a.look])
    if shake_times:  # tremblement de l'image sur les « boom »
        win = "+".join(f"between(t\\,{t:.2f}\\,{t + 0.45:.2f})" for t in shake_times)
        m = 24
        vf.append(f"scale={W + 2 * m}:{H + 2 * m},crop={W}:{H}:"
                  f"x='{m}+({win})*{m}*sin(t*73)':y='{m}+({win})*{m}*cos(t*61)'")
    if a.banner:  # bandeau sobre : sujet · lieu · date · source
        parts = [x.strip() for x in a.banner.split("|")]
        y0 = int(H * 0.775)
        vf.append(f"drawbox=x=40:y={y0}:w={W - 200}:h=118:color=0x08142B@0.92:t=fill,"
                  f"drawbox=x=40:y={y0}:w=12:h=118:color=0xE63946:t=fill")
        for k, txt in enumerate(parts[:2]):
            txt = txt.replace(":", "\\:").replace("'", "\\'").replace(",", "\\,")
            vf.append(f"drawtext=fontfile='{ff_escape(FONT_FILE)}':text='{txt}':fontsize={38 if k == 0 else 26}:"
                      f"fontcolor={'white' if k == 0 else '0xC9D3E3'}:x=74:y={y0 + (18 if k == 0 else 70)}")
    vf.append(f"ass='{ff_escape(ass)}':fontsdir='{ff_escape(FONTS_DIR)}'")
    fc.append(f"[0:v]{','.join(vf)}[v0]")
    vlast = "v0"

    tmp = os.path.dirname(ass)
    for i, ov in enumerate(overlays):  # emojis + stickers avec effet « pop » et léger balancement
        pattern = animate_overlay(ov["file"], ov["dur"], ov["size"], os.path.join(tmp, f"ov{i}"))
        inputs += ["-framerate", str(FPS), "-i", pattern]
        fc.append(f"[{n}:v]format=rgba,setpts=PTS-STARTPTS+{ov['t']:.3f}/TB[o{i}]")
        fc.append(f"[{vlast}][o{i}]overlay=x='{ov['x']}-w/2':y='{ov['y']}-h/2':eof_action=pass[vo{i}]")
        vlast = f"vo{i}"
        n += 1

    if a.logo:
        inputs += ["-i", a.logo]
        s, r = a.logo_size, a.logo_size / 2
        fc.append(f"[{n}:v]scale={s}:{s}:force_original_aspect_ratio=increase,crop={s}:{s},format=rgba,"
                  f"geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='if(lte(hypot(X-{r},Y-{r}),{r}),alpha(X,Y),0)'[lg]")
        fc.append(f"[{vlast}][lg]overlay=W-w-40:60[vl]")
        vlast = "vl"
        n += 1
    if a.handle:
        txt = a.handle.replace(":", "\\:").replace("'", "\\'")
        fc.append(f"[{vlast}]drawtext=fontfile='{ff_escape(FONT_FILE)}':text='{txt}':fontsize=34:"
                  f"fontcolor=white@0.85:borderw=2:bordercolor=black@0.6:x=w-tw-40:y=h*0.62[vh]")
        vlast = "vh"

    # --- audio : voix + musique (baissée sous la voix) + effets sonores ---
    fc.append("[1:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[va][vk]")
    mix = ["[va]"]
    if a.music:
        inputs += ["-stream_loop", "-1", "-i", a.music]
        fc.append(f"[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={a.music_volume}[m]")
        fc.append("[m][vk]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[md]")
        mix.append("[md]")
        n += 1
    else:
        fc.append("[vk]anullsink")
    for i, (t, path, vol) in enumerate(sfx_events):
        inputs += ["-i", path]
        d = int(max(0, t) * 1000)
        fc.append(f"[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={vol},adelay={d}|{d}[s{i}]")
        mix.append(f"[s{i}]")
        n += 1
    if len(mix) > 1:
        fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,alimiter=limit=0.95[am]")
    else:
        fc.append("[va]anull[am]")
    fc.append("[am]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]")  # niveau social (-16 LUFS), 48 kHz

    script = os.path.join(os.path.dirname(ass), "graph.txt")
    with open(script, "w") as f:
        f.write(";\n".join(fc))
    run(["ffmpeg", "-y", *inputs, "-filter_complex_script", script,
         "-map", f"[{vlast}]", "-map", "[a]", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out])


# --------------------------------------------------------------------------- #
def main():
    p = argparse.ArgumentParser(description="Génère une vidéo verticale faceless avec sous-titres animés.")
    p.add_argument("--script", help="Texte du script (voir l'aide en haut du fichier pour emojis/effets).")
    p.add_argument("--audio", help="Voix off. Sans --audio, voix de synthèse espeak-ng.")
    p.add_argument("--broll", help="Dossier d'images/vidéos utilisées dans l'ordre alphabétique.")
    p.add_argument("--shuffle", action="store_true", help="Mélanger l'ordre des plans.")
    p.add_argument("--logo", help="Image du logo (affichée ronde en haut à droite).")
    p.add_argument("--logo-size", type=int, default=170)
    p.add_argument("--handle", help="Texte discret affiché à droite, ex. @moncompte.")
    p.add_argument("--music", help="Musique de fond (baisse automatiquement quand la voix parle).")
    p.add_argument("--music-volume", type=float, default=0.18)
    # effets visuels
    p.add_argument("--transition", default="mix", choices=["mix", "punch", "flash", "slide", "none"],
                   help="Effet à chaque changement de plan (défaut : mélange).")
    p.add_argument("--look", default="cinema", choices=list(LOOKS), help="Étalonnage / grain / vignette.")
    p.add_argument("--fit", default="cover", choices=["cover", "contain"],
                   help="contain : image entière sur fond flouté (jamais rognée ni déformée).")
    p.add_argument("--tag", default="", help="Étiquette sur les images, ex. « ILLUSTRATION IA ».")
    p.add_argument("--tag-skip", default="", help="Fichiers sans étiquette, séparés par des virgules.")
    p.add_argument("--banner", default="", help="Bandeau sobre « Titre | sous-titre (lieu, date, source) ».")
    # effets sonores
    p.add_argument("--sfx-dir", help="Dossier de vos propres sons (boom.mp3 remplace le boom intégré, etc.).")
    p.add_argument("--no-auto-sfx", action="store_true",
                   help="Désactive les sons automatiques (whoosh aux coupes, pop sur emojis/stickers).")
    p.add_argument("--sfx-volume", type=float, default=0.55)
    # emojis / stickers
    p.add_argument("--auto-emoji", action="store_true", help="Ajoute des emojis selon les mots-clés.")
    p.add_argument("--emoji-size", type=int, default=230)
    p.add_argument("--stickers", help="Dossier des stickers (PNG/WebP transparents ou GIF).")
    p.add_argument("--sticker-size", type=int, default=380)
    # sous-titres
    p.add_argument("--color", default="#9BFF00", help="Couleur du mot-clé (défaut vert fluo).")
    p.add_argument("--font-size", type=int, default=74)
    p.add_argument("--caption-y", type=float, default=0.5, help="Position verticale (0=haut, 1=bas).")
    p.add_argument("--uppercase", action="store_true")
    p.add_argument("--cut", type=float, default=3.0, help="Durée moyenne d'un plan en secondes.")
    p.add_argument("--whisper-model", default="small")
    p.add_argument("--no-whisper", action="store_true")
    p.add_argument("--language", default="fr")
    p.add_argument("--timings", help="Réutiliser un fichier *_timings.json corrigé à la main.")
    p.add_argument("--out", default="video.mp4")
    a = p.parse_args()

    if not a.script and not a.audio and not a.timings:
        p.error("il faut au moins --script ou --audio")

    tmp = tempfile.mkdtemp(prefix="faceless_")
    stem = os.path.splitext(a.out)[0]
    script_text = open(a.script, encoding="utf-8").read() if a.script else ""
    script_words, events = parse_script(script_text) if script_text else ([], [])

    print("1/4  Voix off")
    voice = a.audio
    if not voice:
        voice = os.path.join(tmp, "voix.wav")
        tts_espeak(script_text, voice, voice=a.language)
        print("  voix de synthèse espeak-ng (qualité test : remplacez par votre vraie voix)")
    total = media_duration(voice) + 0.3

    print("2/4  Synchronisation des sous-titres")
    if a.timings:
        words = json.load(open(a.timings, encoding="utf-8"))
        mapping = map_script_to_spoken(script_words, words) if script_words else {}
        print("  horodatages relus depuis", a.timings)
    else:
        words = None if a.no_whisper else whisper_words(voice, a.whisper_model, a.language)
        if words:
            print(f"  Whisper : {len(words)} mots détectés")
            mapping = map_script_to_spoken(script_words, words) if script_words else {}
        else:
            if not script_words:
                sys.exit("Erreur : Whisper indisponible, fournissez le texte avec --script.")
            words = approx_align([dict(w) for w in script_words], voice)
            mapping = {i: i for i in range(len(words))}
            print(f"  alignement approximatif sur les silences : {len(words)} mots")
        with open(stem + "_timings.json", "w", encoding="utf-8") as f:
            json.dump([{k: v for k, v in w.items() if k != "i"} for w in words], f, ensure_ascii=False, indent=1)
    for ev in events:
        ev["word"] = mapping.get(ev["word"], min(ev["word"], len(words) - 1))

    chunks = make_chunks(words)
    if a.auto_emoji:
        taken = {ev["word"] for ev in events if ev["type"] == "emoji"}
        events += [e for e in auto_emoji_events(chunks, words) if e["word"] not in taken]
    ass = os.path.join(tmp, "subs.ass")
    write_ass(chunks, ass, a.color, a.font_size, a.caption_y, a.uppercase)
    write_srt(chunks, stem + ".srt")

    print("3/4  Montage des plans")
    media = []
    if a.broll:
        media = sorted(os.path.join(a.broll, f) for f in os.listdir(a.broll)
                       if os.path.splitext(f)[1].lower() in VIDEO_EXT | IMAGE_EXT)
        if not media:
            print("  aucun média trouvé dans", a.broll, "-> fond animé")
    img_plan = []
    for ev in events:
        if ev["type"] == "img":
            paths = []
            for f in ev["value"]:
                p = f if os.path.isabs(f) else os.path.join(a.broll or ".", f)
                if os.path.exists(p):
                    paths.append(p)
                else:
                    print(f"  image « {f} » introuvable (ignorée)")
            if paths:
                img_plan.append((0.0 if ev["word"] == 0 else words[ev["word"]]["start"], paths))
    img_plan.sort(key=lambda x: x[0])
    segments = cut_points(chunks, total, a.cut, [t for t, _ in img_plan])
    OPTS.update(fit=a.fit, tag=a.tag, tag_skip=tuple(x.strip() for x in a.tag_skip.split(",") if x.strip()))
    base = build_broll(media, segments, tmp, a.shuffle, a.transition, img_plan)

    print("4/4  Effets, sous-titres, emojis, stickers, sons")
    overlays = build_overlays(events, words, chunks, a, tmp)
    cache, sfx_events, shake = {}, [], []
    for ev in events:
        if ev["type"] == "sfx":
            f = sfx_file(ev["value"], tmp, a.sfx_dir, cache)
            if f:
                t = words[ev["word"]]["start"]
                sfx_events.append((t - (0.15 if ev["value"] == "whoosh" else 0.0), f, a.sfx_volume * 1.3))
                if ev["value"] == "boom":
                    shake.append(t)
    if not a.no_auto_sfx:
        wh = sfx_file("whoosh", tmp, a.sfx_dir, cache)
        if wh:
            sfx_events += [(s - 0.18, wh, a.sfx_volume * 0.6) for s, _ in segments[1:]]
        pop = sfx_file("pop", tmp, a.sfx_dir, cache)
        if pop:
            sfx_events += [(ov["t"], pop, a.sfx_volume) for ov in overlays]
    final_mix(base, voice, ass, a.out, total, a, overlays, sfx_events, shake)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nTerminé : {a.out}  ({total:.1f} s, {len(segments)} plans, {len(chunks)} sous-titres, "
          f"{len(overlays)} emojis/stickers, {len(sfx_events)} effets sonores)")
    print(f"Fichiers annexes : {stem}.srt  {stem}_timings.json")


if __name__ == "__main__":
    main()
