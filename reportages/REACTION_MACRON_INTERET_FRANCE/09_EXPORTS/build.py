"""Vidéo de réaction 9:16 : accroche -> extrait Macron sous-titré -> 3 cartes COMMENTAIRE -> question + sources.
Usage : python3 build.py CLIP WHISPER_JSON FAceless_DIR OUT_DIR"""
import json, math, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

CLIP, WJSON, FDIR, OUT = sys.argv[1:5]
sys.path.insert(0, FDIR)
import faceless as F  # noqa: E402

W, H, FPS = 1080, 1920, 30
NAVY, NAVY2, RED, WHITE, GREY = (8, 20, 43), (16, 36, 70), (230, 57, 70), (255, 255, 255), (200, 210, 225)
FONT = os.path.join(FDIR, "fonts", "Montserrat_800ExtraBold.ttf")
T0, T1 = 21.70, 55.10  # extrait conservé, d'un seul tenant (aucune coupe à l'intérieur)
os.makedirs(OUT, exist_ok=True)


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode:
        sys.exit(r.stderr[-2500:])


def font(size):
    return ImageFont.truetype(FONT, size)


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if d.textlength(t, font=f) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = word
    return lines + [cur] if cur else lines


def ease(u):
    u = max(0.0, min(1.0, u))
    return 1 - (1 - u) ** 3


# ---------- arrière-plan commun : image de la conférence, floutée et assombrie ----------
still = os.path.join(OUT, "still.png")
run(["ffmpeg", "-v", "error", "-y", "-ss", "23", "-i", CLIP, "-frames:v", "1", still])
bg = Image.open(still).convert("RGB")
r = max(W / bg.width, H / bg.height)
bg = bg.resize((int(bg.width * r) + 1, int(bg.height * r) + 1)).crop((0, 0, W, H)).filter(ImageFilter.GaussianBlur(28))
bg = Image.blend(bg, Image.new("RGB", (W, H), NAVY), 0.72)


def label(d, text, y=150, color=RED):
    f = font(34)
    tw = d.textlength(text, font=f)
    d.rectangle((60, y, 60 + tw + 44, y + 64), fill=color)
    d.text((82, y + 12), text, font=f, fill=WHITE)


def frames(name, dur, draw_fn):
    folder = os.path.join(OUT, name)
    os.makedirs(folder, exist_ok=True)
    for i in range(int(round(dur * FPS))):
        im = bg.copy()
        draw_fn(im, ImageDraw.Draw(im), i / FPS, dur)
        im.save(f"{folder}/{i:04d}.png")
    out = os.path.join(OUT, name + ".mp4")
    run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{folder}/%04d.png",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", out])
    return out


# ---------- A. accroche (3 s) ----------
def hook(im, d, t, dur):
    label(d, "RÉACTION")
    f = font(92)
    lines = ["MACRON :", "« C'EST", "L'INTÉRÊT", "DE LA FRANCE »"]
    for k, line in enumerate(lines):
        u = ease((t - 0.12 * k) / 0.35)
        if u <= 0:
            continue
        y = 640 + k * 118 + int((1 - u) * 40)
        tw = d.textlength(line, font=f)
        if k == 0:
            d.rectangle((60, y - 6, 60 + tw + 40, y + 108), fill=RED)
        d.text((80, y), line, font=f, fill=WHITE)
    d.text((80, 1180), "Emmanuel Macron sur le soutien à l'Ukraine", font=font(36), fill=GREY)


A = frames("A_accroche", 3.0, hook)

# ---------- B. extrait Macron, sous-titré en français ----------
words = json.load(open(WJSON))
fix = {"unit": "unie"}
seg = []
for i, w in enumerate(words):
    if w["start"] >= T0 - 0.05 and w["end"] <= T1 + 0.05:
        w = dict(w, text=fix.get(w["text"], w["text"]))
        if i == 153:  # « la sécurité des Françaises et des Français » (vérifié avec Whisper medium)
            w["text"] = "Françaises"
        w["start"] -= T0
        w["end"] -= T0
        seg.append(w)
seg[0]["text"] = seg[0]["text"].capitalize()
chunks = F.make_chunks(seg)
ass = os.path.join(OUT, "macron.ass")
F.write_ass(chunks, ass, "#FF4D5A", 66, 0.66, False)
F.write_srt(chunks, os.path.join(OUT, "macron.srt"))
B = os.path.join(OUT, "B_macron.mp4")
fw = W - 40
banner = ("drawbox=x=40:y=1488:w=880:h=118:color=0x08142B@0.92:t=fill,"
          "drawbox=x=40:y=1488:w=12:h=118:color=0xE63946:t=fill,"
          f"drawtext=fontfile='{FONT}':text='EMMANUEL MACRON':fontsize=38:fontcolor=white:x=74:y=1506,"
          f"drawtext=fontfile='{FONT}':text='Conférence de presse · Bruxelles · date à vérifier · Images \\: DRM News':"
          "fontsize=24:fontcolor=0xC9D3E3:x=74:y=1560")
fc = (f"[0:v]split=2[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:2,"
      f"eq=brightness=-0.22:saturation=0.7[bg];[b]scale={fw}:-2[fg];"
      f"[bg][fg]overlay=x=(W-w)/2:y={int(H * 0.36)}-h/2,setsar=1,{banner},"
      f"ass='{ass}':fontsdir='{os.path.join(FDIR, 'fonts')}',format=yuv420p[v]")
run(["ffmpeg", "-v", "error", "-y", "-ss", f"{T0}", "-t", f"{T1 - T0:.2f}", "-i", CLIP, "-filter_complex", fc,
     "-map", "[v]", "-map", "0:a", "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
     "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", B])

# ---------- C. trois cartes de commentaire ----------
PHRASES = [
    ("Emmanuel Macron assure que soutenir l'Ukraine relève de l'intérêt national français.",
     "Mais depuis quand l'intérêt de la France consiste-t-il à prolonger une guerre sans issue ?"),
    ("Notre intérêt national, c'est de protéger les Français, de défendre nos frontières "
     "et de préserver notre économie.", ""),
    ("La France doit retrouver une diplomatie indépendante et œuvrer à la paix,",
     "pas s'enfermer dans une logique d'escalade !"),
]
DURS = [8.0, 6.0, 6.5]


def card(texts):
    def draw(im, d, t, dur):
        label(d, "COMMENTAIRE")
        d.text((60, 232), "Opinion, pas un fait établi", font=font(28), fill=GREY)
        f1, f2 = font(64), font(64)
        y = 520
        blocks = [(texts[0], f1, WHITE)] + ([(texts[1], f2, (255, 120, 128))] if texts[1] else [])
        k = 0
        for bi, (txt, f, col) in enumerate(blocks):
            for line in wrap(d, txt, f, W - 140):
                start = 0.15 + 0.16 * k + (0.9 if bi == 1 else 0)
                u = ease((t - start) / 0.4)
                if u > 0:
                    layer = Image.new("RGBA", (W, 90), (0, 0, 0, 0))
                    ImageDraw.Draw(layer).text((70, 0), line, font=f, fill=col + (int(255 * u),))
                    im.paste(layer, (int((1 - u) * 30), y + int((1 - u) * 24)), layer)
                y += 84
                k += 1
            y += 40
        fade = ease((dur - t) / 0.25)
        if fade < 1:
            im.paste(Image.blend(im, bg, 1 - fade))
    return draw


C = [frames(f"C_carte{i + 1}", DURS[i], card(PHRASES[i])) for i in range(3)]


# ---------- D. question + sources (4,5 s) ----------
def outro(im, d, t, dur):
    u = ease(t / 0.4)
    f = font(70)
    for k, line in enumerate(["ET VOUS,", "QU'EN PENSEZ-VOUS ?"]):
        tw = d.textlength(line, font=f)
        d.text(((W - tw) / 2, 700 + k * 110 + (1 - u) * 30), line, font=f, fill=WHITE if k == 0 else (255, 120, 128))
    if t > 1.2:
        fs = font(27)
        y = 1180
        for line in ["SOURCES", "Extrait : conférence de presse d'Emmanuel Macron,",
                     "Bruxelles — images DRM News (date à vérifier).",
                     "Texte de réaction : commentaire (opinion)."]:
            d.text((90, y), line, font=fs, fill=GREY if line != "SOURCES" else RED)
            y += 46


D = frames("D_fin", 4.5, outro)
json.dump({"A": A, "B": B, "C": C, "D": D, "durs": [3.0, T1 - T0] + DURS + [4.5]},
          open(os.path.join(OUT, "parts.json"), "w"), indent=1)
print("ok")
