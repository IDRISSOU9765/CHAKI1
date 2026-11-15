#!/usr/bin/env python3
"""
Générateur de vidéos verticales « faceless » (style TikTok / Reels / Shorts).

Entrées : un texte (script), une voix off (ou voix de synthèse), un dossier
d'images/vidéos (B-roll), un logo optionnel et une musique optionnelle.
Sortie  : un MP4 1080x1920 avec sous-titres mot à mot, mot-clé en couleur,
          changement de plan toutes les ~3 s, logo rond en haut à droite.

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

W, H, FPS = 1080, 1920, 30
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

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


# --------------------------------------------------------------------------- #
# Utilitaires
# --------------------------------------------------------------------------- #
def run(cmd, quiet=True):
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        sys.stderr.write("\nCommande échouée : " + " ".join(cmd) + "\n" + res.stderr[-3000:] + "\n")
        sys.exit(1)
    if not quiet:
        print(res.stdout)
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
    r, g, b = c[0:2], c[2:4], c[4:6]
    return f"&H00{b}{g}{r}&".upper()


def norm(word):
    w = unicodedata.normalize("NFC", word.lower())
    return re.sub(r"[^\w']", "", w)


# --------------------------------------------------------------------------- #
# Script : lecture des mots (et des mots-clés marqués *comme ça*)
# --------------------------------------------------------------------------- #
def parse_script(text):
    """Retourne une liste de dicts {text, forced, pause} à partir du script."""
    words = []
    for raw in text.split():
        forced = False
        if "*" in raw:
            forced = True
            raw = raw.replace("*", "")
        pause = 0.0
        if re.search(r"[.!?…]+[\"»)]*$", raw):
            pause = 2.0
        elif re.search(r"[,;:]+[\"»)]*$", raw):
            pause = 1.0
        display = re.sub(r"^[\"«(]+|[\"»).,;:!?…]+$", "", raw)
        if display:
            words.append({"text": display, "forced": forced, "pause": pause})
    return words


# --------------------------------------------------------------------------- #
# Voix
# --------------------------------------------------------------------------- #
def tts_espeak(text, out_wav, voice="fr", speed=165):
    clean = text.replace("*", "")
    run(["espeak-ng", "-v", voice, "-s", str(speed), "-w", out_wav, clean])


# --------------------------------------------------------------------------- #
# Synchronisation mot à mot
# --------------------------------------------------------------------------- #
def whisper_words(audio, model_size, language):
    """Horodatage mot à mot par faster-whisper. Retourne None si indisponible."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("  faster-whisper non installé -> synchronisation approximative.")
        return None
    try:
        model = WhisperModel(model_size, device="cpu", compute_type="int8")
    except Exception as e:  # modèle non téléchargeable (réseau bloqué, etc.)
        print(f"  Modèle Whisper « {model_size} » indisponible ({type(e).__name__}) "
              "-> synchronisation approximative.")
        return None
    segments, _ = model.transcribe(audio, language=language, word_timestamps=True, vad_filter=True)
    words = []
    for seg in segments:
        for w in seg.words or []:
            t = w.word.strip()
            pause = 2.0 if re.search(r"[.!?…]$", t) else (1.0 if re.search(r"[,;:]$", t) else 0.0)
            t = re.sub(r"^[\"«(]+|[\"»).,;:!?…]+$", "", t)
            if t:
                words.append({"text": t, "start": w.start, "end": w.end,
                              "forced": False, "pause": pause})
    return words


def speech_intervals(audio, total):
    """Intervalles de parole détectés par silencedetect (ffmpeg)."""
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", audio, "-af",
         "silencedetect=noise=-35dB:d=0.18", "-f", "null", "-"],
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
    """Répartit les mots sur les zones de parole, proportionnellement à leur longueur."""
    total = media_duration(audio)
    speech = speech_intervals(audio, total)
    speech_len = sum(e - s for s, e in speech)
    weights = [max(2, len(norm(w["text"]))) + 1 for w in words]
    wsum = float(sum(weights))

    def to_real(t):  # temps "parole seule" -> temps réel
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


def apply_forced_keywords(words, script_words):
    forced = {norm(w["text"]) for w in script_words if w["forced"]}
    for w in words:
        if norm(w["text"]) in forced:
            w["forced"] = True
    return words


# --------------------------------------------------------------------------- #
# Découpage en sous-titres de 1 à 3 mots + choix du mot-clé
# --------------------------------------------------------------------------- #
def make_chunks(words, max_words=3, max_chars=18):
    chunks, cur = [], []
    for i, w in enumerate(words):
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
            cands = [(len(norm(w["text"])), k) for k, w in enumerate(c)
                     if norm(w["text"]).split("'")[-1] not in STOPWORDS
                     and len(norm(w["text"]).split("'")[-1]) >= 4]
            idx = [max(cands)[1]] if cands else []
        out.append({"words": [w["text"] for w in c], "hl": idx, "start": start, "end": max(end, start + 0.2)})
    return out


# --------------------------------------------------------------------------- #
# Sous-titres ASS (style : blanc gras, contour noir, mot-clé en couleur, effet "pop")
# --------------------------------------------------------------------------- #
def ass_time(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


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
    lines = []
    y = int(H * y_frac)
    for c in chunks:
        parts = []
        for k, w in enumerate(c["words"]):
            w = w.upper() if uppercase else w
            w = w.replace("{", "(").replace("}", ")")
            parts.append(f"{{\\c{hl}}}{w}{{\\c&H00FFFFFF&}}" if k in c["hl"] else w)
        text = " ".join(parts)
        anim = f"{{\\pos({W // 2},{y})\\fscx75\\fscy75\\t(0,90,\\fscx105\\fscy105)\\t(90,150,\\fscx100\\fscy100)}}"
        lines.append(f"Dialogue: 0,{ass_time(c['start'])},{ass_time(c['end'])},Cap,,0,0,0,,{anim}{text}")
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
# Montage des plans (B-roll)
# --------------------------------------------------------------------------- #
def cut_points(chunks, total, cut_len):
    """Coupe sur le début d'un sous-titre dès que ~cut_len secondes sont écoulées."""
    cuts, last = [0.0], 0.0
    for c in chunks:
        if c["start"] - last >= cut_len * 0.85:
            cuts.append(c["start"])
            last = c["start"]
    if total - cuts[-1] < cut_len * 0.4 and len(cuts) > 1:
        cuts.pop()
    cuts.append(total)
    return list(zip(cuts[:-1], cuts[1:]))


def render_segment(src, dur, offset, out, idx):
    cover = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    if src is None:  # fond animé par défaut
        hue = (idx * 47) % 360
        run(["ffmpeg", "-y", "-f", "lavfi", "-i",
             f"gradients=s={W}x{H}:c0=0x0b1026:c1=0x3a1c71:x0=0:y0=0:x1={W}:y1={H}:speed=0.02:d={dur}:r={FPS}",
             "-vf", f"hue=h={hue},format=yuv420p", "-t", f"{dur:.3f}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", out])
        return
    ext = os.path.splitext(src)[1].lower()
    frames = max(1, int(round(dur * FPS)))
    if ext in IMAGE_EXT:  # effet Ken Burns (zoom lent) sur les images
        zin = idx % 2 == 0
        z = f"1+0.12*on/{frames}" if zin else f"1.12-0.12*on/{frames}"
        vf = (f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
              f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},"
              "setsar=1,format=yuv420p")
        run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", src, "-vf", vf,
             "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", out])
    else:
        run(["ffmpeg", "-y", "-stream_loop", "-1", "-ss", f"{offset:.3f}", "-i", src,
             "-vf", f"{cover},fps={FPS},format=yuv420p", "-an", "-frames:v", str(frames),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", out])


def build_broll(media, segments, tmp, shuffle):
    files = list(media)
    if shuffle:
        random.shuffle(files)
    offsets = {f: 0.0 for f in files}
    durs = {f: media_duration(f) for f in files if os.path.splitext(f)[1].lower() in VIDEO_EXT}
    parts = []
    for i, (a, b) in enumerate(segments):
        dur = b - a
        src = files[i % len(files)] if files else None
        off = 0.0
        if src in durs:
            off = offsets[src]
            if durs[src] and off + dur > durs[src]:
                off = 0.0
            offsets[src] = off + dur
        out = os.path.join(tmp, f"seg_{i:04d}.mp4")
        print(f"  plan {i + 1}/{len(segments)}  {dur:4.1f}s  {os.path.basename(src) if src else '(fond)'}")
        render_segment(src, dur, off, out, i)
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
def ff_escape(path):
    return path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def final_mix(base, voice, ass, out, total, music, music_vol, logo, logo_size, handle):
    inputs = ["-i", base, "-i", voice]
    fc = [f"[0:v]ass='{ff_escape(ass)}':fontsdir='{ff_escape(FONTS_DIR)}'[v0]"]
    vlast = "v0"
    n = 2
    if logo:
        inputs += ["-i", logo]
        r = logo_size / 2
        fc.append(
            f"[{n}:v]scale={logo_size}:{logo_size}:force_original_aspect_ratio=increase,"
            f"crop={logo_size}:{logo_size},format=rgba,"
            f"geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='if(lte(hypot(X-{r},Y-{r}),{r}),alpha(X,Y),0)'[lg]")
        fc.append(f"[{vlast}][lg]overlay=W-w-40:60[v1]")
        vlast = "v1"
        n += 1
    if handle:
        txt = handle.replace(":", "\\:").replace("'", "\\'")
        fc.append(f"[{vlast}]drawtext=fontfile='{ff_escape(FONT_FILE)}':text='{txt}':fontsize=34:"
                  f"fontcolor=white@0.85:borderw=2:bordercolor=black@0.6:x=w-tw-40:y=h*0.62[v2]")
        vlast = "v2"
    if music:
        inputs += ["-stream_loop", "-1", "-i", music]
        fc.append("[1:a]aformat=sample_rates=44100:channel_layouts=stereo,asplit=2[va][vk]")
        fc.append(f"[{n}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={music_vol}[m]")
        fc.append("[m][vk]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[md]")
        fc.append("[va][md]amix=inputs=2:duration=first:normalize=0[a]")
    else:
        fc.append("[1:a]aformat=sample_rates=44100:channel_layouts=stereo[a]")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc),
         "-map", f"[{vlast}]", "-map", "[a]", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])


# --------------------------------------------------------------------------- #
def main():
    p = argparse.ArgumentParser(description="Génère une vidéo verticale faceless avec sous-titres animés.")
    p.add_argument("--script", help="Fichier texte du script (mettre *mot* pour forcer la couleur).")
    p.add_argument("--audio", help="Voix off (mp3/wav/m4a...). Sans --audio, voix de synthèse espeak-ng.")
    p.add_argument("--broll", help="Dossier d'images/vidéos utilisées dans l'ordre alphabétique.")
    p.add_argument("--shuffle", action="store_true", help="Mélanger l'ordre des plans.")
    p.add_argument("--logo", help="Image du logo (affichée ronde en haut à droite).")
    p.add_argument("--logo-size", type=int, default=170)
    p.add_argument("--handle", help="Texte discret affiché à droite, ex. @moncompte.")
    p.add_argument("--music", help="Musique de fond (baisse automatiquement quand la voix parle).")
    p.add_argument("--music-volume", type=float, default=0.18)
    p.add_argument("--color", default="#9BFF00", help="Couleur du mot-clé (défaut vert fluo).")
    p.add_argument("--font-size", type=int, default=74)
    p.add_argument("--caption-y", type=float, default=0.5, help="Position verticale (0=haut, 1=bas).")
    p.add_argument("--uppercase", action="store_true", help="Sous-titres en majuscules.")
    p.add_argument("--cut", type=float, default=3.0, help="Durée moyenne d'un plan en secondes.")
    p.add_argument("--whisper-model", default="small", help="tiny/base/small/medium (si disponible).")
    p.add_argument("--no-whisper", action="store_true", help="Ne pas tenter Whisper.")
    p.add_argument("--language", default="fr")
    p.add_argument("--timings", help="Réutiliser un fichier *_timings.json corrigé à la main.")
    p.add_argument("--out", default="video.mp4")
    a = p.parse_args()

    if not a.script and not a.audio and not a.timings:
        p.error("il faut au moins --script ou --audio")

    tmp = tempfile.mkdtemp(prefix="faceless_")
    stem = os.path.splitext(a.out)[0]
    script_text = open(a.script, encoding="utf-8").read() if a.script else ""
    script_words = parse_script(script_text) if script_text else []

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
        print("  horodatages relus depuis", a.timings)
    else:
        words = None if a.no_whisper else whisper_words(voice, a.whisper_model, a.language)
        if words:
            print(f"  Whisper : {len(words)} mots détectés")
            words = apply_forced_keywords(words, script_words)
        else:
            if not script_words:
                sys.exit("Erreur : Whisper indisponible, fournissez le texte avec --script.")
            words = approx_align([dict(w) for w in script_words], voice)
            print(f"  alignement approximatif sur les silences : {len(words)} mots")
        with open(stem + "_timings.json", "w", encoding="utf-8") as f:
            json.dump(words, f, ensure_ascii=False, indent=1)

    chunks = make_chunks(words)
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
    segments = cut_points(chunks, total, a.cut)
    base = build_broll(media, segments, tmp, a.shuffle)

    print("4/4  Assemblage final (sous-titres, logo, musique)")
    final_mix(base, voice, ass, a.out, total, a.music, a.music_volume, a.logo, a.logo_size, a.handle)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nTerminé : {a.out}  ({total:.1f} s, {len(segments)} plans, {len(chunks)} sous-titres)")
    print(f"Fichiers annexes : {stem}.srt  {stem}_timings.json")


if __name__ == "__main__":
    main()
