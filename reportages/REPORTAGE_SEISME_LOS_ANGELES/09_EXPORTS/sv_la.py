"""SOURCE VRAI — Séisme de Los Angeles (28/11/2026). Style validé : survol satellite + cartes de presse + bandeau INFO.
Usage : python3 sv_la.py BUILD_DIR SAT_JPG UPLOAD_DIR LOGO FONTS_DIR OUT_DIR [TEMPS_TEST]"""
import json, math, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

BD, SAT, UP, LOGO, FDIR, OUT = sys.argv[1:7]
TEST = sys.argv[7] if len(sys.argv) > 7 else ""
W, H, FPS = 1080, 1920, 30
RED, WHITE, INK, PAPER, GREY = (230, 57, 70), (255, 255, 255), (22, 22, 26), (250, 249, 246), (110, 110, 118)
SANS = os.path.join(FDIR, "Montserrat_800ExtraBold.ttf")
SERIF = next(p for p in ["/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
                         "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"] if os.path.exists(p))
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
_fc = {}


def F(path, s):
    if (path, s) not in _fc:
        _fc[(path, s)] = ImageFont.truetype(path, s)
    return _fc[(path, s)]


def ease(u):
    u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


def out(u):
    u = max(0.0, min(1.0, u)); return 1 - (1 - u) ** 3


words = json.load(open(f"{BD}/words.json"))
END = words[-1]["end"] + 0.35
TOTAL = END + 4.8


def wt(text, n=1):
    k = 0
    for w in words:
        if w["text"].lower() == text.lower():
            k += 1
            if k == n:
                return w["start"]
    raise KeyError(text)


T = dict(epi=wt("l'épicentre"), sec=wt("la", 1) if False else wt("secousse") - 0.15, lax=wt("à"), maire=wt("mais", 1),
         fumee=wt("au", 2) if False else wt("même") - 0.2, pas=wt("il"), chev=wt("selon", 2), risque=wt("aucun", 1),
         bilan=wt("les", 2) if False else wt("pompiers") - 0.15, repl=wt("mais", 2))

# ---------- satellite Landsat (BBOX 32.6..35.0 N, -119.6..-117.2 E) ----------
LAT0, LAT1, LON0, LON1 = 32.6, 35.0, -119.6, -117.2
sat = Image.open(SAT).convert("RGB")
sat = ImageEnhance.Color(sat).enhance(0.8)
sat = ImageEnhance.Brightness(sat).enhance(0.82)
sat = ImageEnhance.Contrast(sat).enhance(1.2)
SW, SH = sat.size
PXD_X, PXD_Y = SW / (LON1 - LON0), SH / (LAT1 - LAT0)

EPI = (-118.50, 33.86)  # ~6 miles OSO de Manhattan Beach (USGS, préliminaire) — position approximative
PLACES = {"MANHATTAN BEACH": (-118.4109, 33.8847), "SANTA MONICA": (-118.4912, 34.0195),
          "LAX": (-118.4085, 33.9416), "RAFFINERIE CHEVRON": (-118.4130, 33.9119), "LOS ANGELES": (-118.2437, 34.0522)}
ANCHOR = 0.30  # le point visé apparaît à 30 % de la hauteur, au-dessus des cartes
KEYS = [(0.0, -118.33, 34.00, 1.25), (T["epi"], -118.47, 33.88, 0.62), (T["sec"], -118.47, 33.95, 0.55),
        (T["lax"], -118.41, 33.94, 0.30), (T["fumee"], -118.413, 33.913, 0.26), (T["bilan"], -118.44, 33.92, 0.55),
        (END, -118.35, 33.98, 1.2), (TOTAL, -118.35, 33.98, 1.3)]


def view(t):
    for (t0, *a), (t1, *b) in zip(KEYS, KEYS[1:]):
        if t <= t1:
            u = ease((t - t0) / max(0.01, t1 - t0))
            lon = a[0] + (b[0] - a[0]) * u; lat = a[1] + (b[1] - a[1]) * u; wd = a[2] * (b[2] / a[2]) ** u
            break
    else:
        lon, lat, wd = KEYS[-1][1:]
    return lon, lat, wd, wd * math.cos(math.radians(lat)) * H / W


def proj(lon, lat, v):
    clon, clat, wd, hd = v
    return ((lon - clon) / wd * W + W / 2, (clat - lat) / hd * H + H * ANCHOR)


vign = Image.new("L", (W, H), 0); vd = ImageDraw.Draw(vign)
for k in range(60):
    vd.rectangle((k * 9, k * 16, W - k * 9, H - k * 16), outline=int(255 * (1 - k / 60) ** 2.2), width=10)
vign = vign.filter(ImageFilter.GaussianBlur(40))
BLACK = Image.new("RGB", (W, H), (0, 0, 0))
REDV = Image.new("RGB", (W, H), (120, 10, 20))


def background(t):
    v = view(t); clon, clat, wd, hd = v
    box = ((clon - wd / 2 - LON0) * PXD_X, (LAT1 - (clat + hd * ANCHOR)) * PXD_Y,
           (clon + wd / 2 - LON0) * PXD_X, (LAT1 - (clat - hd * (1 - ANCHOR))) * PXD_Y)
    im = sat.transform((W, H), Image.EXTENT, box, Image.BILINEAR)
    # légère secousse de caméra au moment de l'épicentre
    if T["epi"] - 0.2 < t < T["epi"] + 1.0:
        k = (1 - (t - T["epi"] + 0.2) / 1.2) * 10
        im = im.transform((W, H), Image.AFFINE, (1, 0, k * math.sin(t * 70), 0, 1, k * math.cos(t * 53)), Image.BILINEAR)
    return Image.composite(BLACK, im, vign), v


def label_box(d, x, y, text, size=22, fill=(10, 10, 12)):
    f = F(MONO, size); tw = d.textlength(text, font=f)
    d.rectangle((x, y, x + tw + 22, y + size + 14), fill=fill); d.text((x + 11, y + 6), text, font=f, fill=WHITE)
    return tw + 22


def flag_us(d, x, y, w=54, h=34):
    for k in range(7):
        d.rectangle((x, y + k * h / 7, x + w, y + (k + 0.5) * h / 7), fill=(178, 34, 52))
    d.rectangle((x, y, x + w, y + h), outline=(20, 20, 20), width=2)
    d.rectangle((x, y, x + w * 0.42, y + h * 0.54), fill=(60, 59, 110))


def markers(d, t, v):
    a = out((t - 1.0) / 0.4)
    if a > 0:
        flag_us(d, 60, 300); label_box(d, 60, 342, "ÉTATS-UNIS · CALIFORNIE", 20)
    # épicentre : point rouge pulsant + ondes
    if t > T["epi"] - 0.1:
        x, y = proj(*EPI, v)
        for k in range(3):
            ph = ((t - T["epi"]) * 0.8 + k / 3) % 1.0
            r = 20 + ph * 260
            d.ellipse((x - r, y - r, x + r, y + r), outline=RED + (int(220 * (1 - ph)),), width=5)
        d.ellipse((x - 16, y - 16, x + 16, y + 16), fill=RED, outline=WHITE, width=4)
        label_box(d, int(min(x + 26, W - 300)), int(y - 18), "ÉPICENTRE · M 5,0", 22, fill=RED)
    for k, (name, (lon, lat)) in enumerate(PLACES.items()):
        s = out((t - 1.6 - 0.3 * k) / 0.3)
        if s <= 0:
            continue
        x, y = proj(lon, lat, v)
        if not (-40 < x < W + 40 and 400 < y < 1380):
            continue
        r = 13 * s
        d.ellipse((x - r, y - 2 * r, x + r, y), fill=WHITE)
        d.ellipse((x - r * .45, y - 1.45 * r, x + r * .45, y - .55 * r), fill=RED)
        if s > 0.9:
            f = F(MONO, 20); tw = d.textlength(name, font=f)
            label_box(d, int(min(max(x + 18, 20), W - tw - 42)), int(y - 22), name, 20)


# ---------- cartes ----------
def wrap_rich(d, text, font, maxw):
    toks, hl = [], False
    for part in text.replace("[[", "\x01").replace("]]", "\x02").split(" "):
        if "\x01" in part:
            hl = True
        toks.append((part.replace("\x01", "").replace("\x02", ""), hl))
        if "\x02" in part:
            hl = False
    lines, cur, cw = [], [], 0
    for tok in toks:
        tw = d.textlength(tok[0] + " ", font=font)
        if cw + tw > maxw and cur:
            lines.append(cur); cur, cw = [], 0
        cur.append(tok); cw += tw
    return lines + [cur]


VH = 640


def card(header, date, body, foot, size=46, kicker=None, video=None):
    CWD = 960 if video else 900
    td = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    fb = F(SERIF, size); lines = wrap_rich(td, body, fb, CWD - 80) if body else []
    lh = int(size * 1.28)
    hh = 70 + (52 if kicker else 0) + (VH + 20 if video else 0) + len(lines) * lh + 90
    im = Image.new("RGBA", (CWD, hh), PAPER + (255,)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, CWD, 62), fill=(14, 14, 18)); d.ellipse((22, 24, 36, 38), fill=RED)
    d.text((50, 16), header, font=F(SANS, 28), fill=WHITE)
    if date:
        f = F(MONO, 22); d.text((CWD - d.textlength(date, font=f) - 22, 20), date, font=f, fill=(200, 200, 205))
    y = 90
    if kicker:
        d.text((40, 84), kicker, font=F(MONO, 22), fill=RED); y += 52
    if video:
        y += VH + 20
    for line in lines:
        x = 40
        for word, hl in line:
            tw = d.textlength(word + " ", font=fb)
            if hl:
                d.rectangle((x - 4, y + 4, x + d.textlength(word, font=fb) + 6, y + size + 8), fill=(244, 160, 168))
            d.text((x, y), word, font=fb, fill=INK); x += tw
        y += lh
    d.text((40, hh - 52), foot, font=F(MONO, 19), fill=GREY)
    return im


V = {"plage": ("579a8496-6947067262033007841.mp4", 2.0), "terminal": ("242719f6-2489077828412743705.mp4", 0.0),
     "torcheres": ("bf7aa845-ssstwitter.com_1795891924242.mp4", 3.0), "fumee": ("f7861e58-iG_89vu56uT078lp.mp4", 0.0)}
SOC = "Images : réseaux sociaux · auteur non identifié"
CARDS = [
    (T["epi"], T["sec"], card("USGS", "28 NOV 2026",
        "Magnitude [[5,0]] · samedi 9 h 30, heure locale · en mer, au large de [[Manhattan Beach]]",
        "Données préliminaires de l'USGS · via CBS LA et Fox Weather", 46, kicker="SÉISME · DONNÉES PRÉLIMINAIRES"), None),
    (T["sec"], T["lax"], card("LITTORAL DE LOS ANGELES", "28 NOV 2026",
        "Secousse [[ressentie dans toute la région]]", SOC + " · lieu exact non vérifié", 40,
        kicker="IMAGES AMATEURS", video=True), "plage"),
    (T["lax"], T["maire"], card("LAX · AÉROPORT", "28 NOV 2026",
        "Des [[vitres brisées]] dans un terminal", SOC, 40, kicker="IMAGES AMATEURS", video=True), "terminal"),
    (T["maire"], T["fumee"], card("KAREN BASS · MAIRE DE LOS ANGELES", "28 NOV 2026",
        "« Quelques vitres brisées et des dalles de plafond détachées à LAX, mais [[les vols n'ont pas été perturbés]]. »",
        "Déclaration · traduction SOURCE VRAI · via CBS LA", 44, kicker="DÉCLARATION OFFICIELLE"), None),
    (T["fumee"], T["pas"], card("EL SEGUNDO", "28 NOV 2026",
        "Fumée et flammes au-dessus de la [[raffinerie Chevron]]", SOC, 40, kicker="IMAGES AMATEURS", video=True), "torcheres"),
    (T["pas"], T["chev"], card("VÉRIFICATION", "",
        "[[PAS UN INCENDIE]] : un torchage de sécurité automatique", "Selon Chevron et la ville d'El Segundo",
        58, kicker="PRÉCISION SOURCE VRAI"), None),
    (T["chev"], T["risque"], card("CHEVRON", "28 NOV 2026",
        "« Les systèmes de sécurité automatiques de la raffinerie se sont activés, entraînant l'utilisation intermittente des [[torchères de sécurité]]. »",
        "Communiqué · traduction SOURCE VRAI · via CBS LA", 42, kicker="DÉCLARATION · CHEVRON"), None),
    (T["risque"], T["bilan"], card("CHEVRON", "28 NOV 2026",
        "[[Aucun risque]] pour la population, selon l'entreprise", SOC, 40,
        kicker="IMAGES AMATEURS · COLONNE DE FUMÉE", video=True), "fumee"),
    (T["bilan"], T["repl"], card("POMPIERS DE LOS ANGELES", "",
        "[[Aucun blessé grave]] ni dégât majeur signalé", "LAFD · via CBS LA", 52, kicker="BILAN"), None),
    (T["repl"], END, card("USGS", "28 NOV 2026",
        "Plus de [[80 répliques]], dont une de magnitude 4,5. D'autres sont attendues.",
        "USGS et Caltech · via CBS LA et Fox Weather", 48, kicker="RÉPLIQUES"), None),
]


def clip_frame(key, tt):
    fn, off = V[key]
    p = f"{OUT}/clip_{key}_{int(round(tt * 30)):05d}.jpg"
    if not os.path.exists(p):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{off + tt:.3f}", "-i", os.path.join(UP, fn),
                        "-frames:v", "1", p], check=True)
    src = Image.open(p).convert("RGB")
    box = Image.new("RGB", (880, VH))
    r = max(880 / src.width, VH / src.height)
    bg = src.resize((int(src.width * r) + 1, int(src.height * r) + 1)).crop((0, 0, 880, VH)).filter(ImageFilter.GaussianBlur(20))
    box.paste(ImageEnhance.Brightness(bg).enhance(0.5), (0, 0))
    r2 = min(880 / src.width, VH / src.height)
    fg = src.resize((int(src.width * r2), int(src.height * r2)), Image.LANCZOS)
    box.paste(fg, ((880 - fg.width) // 2, (VH - fg.height) // 2))
    return box


TICKER = ("SÉISME DE MAGNITUDE 5,0 AU LARGE DE MANHATTAN BEACH (USGS)   •   VITRES BRISÉES À LAX, VOLS NON PERTURBÉS   •   "
          "RAFFINERIE CHEVRON : TORCHAGE DE SÉCURITÉ, PAS UN INCENDIE   •   AUCUN BLESSÉ GRAVE SIGNALÉ   •   RÉPLIQUES ATTENDUES   •   ")
TY, TH = 1408, 64


def ticker(im, t):
    a = out((t - 0.6) / 0.4)
    if a <= 0:
        return
    d = ImageDraw.Draw(im, "RGBA"); d.rectangle((0, TY, W, TY + TH), fill=(10, 10, 14, int(235 * a)))
    f = F(SANS, 30); tw = d.textlength(TICKER, font=f); x = 200 - ((t * 150) % tw)
    strip = Image.new("RGBA", (W, TH), (0, 0, 0, 0)); sd = ImageDraw.Draw(strip)
    while x < W:
        sd.text((x, 14), TICKER, font=f, fill=(255, 255, 255, int(255 * a))); x += tw
    im.paste(strip, (0, TY), strip)
    d.rectangle((0, TY, 170, TY + TH), fill=RED + (int(255 * a),))
    d.text((34, TY + 12), "INFO", font=F(SANS, 36), fill=(255, 255, 255, int(255 * a)))
    d.polygon([(170, TY), (190, TY + TH // 2), (170, TY + TH)], fill=RED + (int(255 * a),))


logo = Image.open(LOGO).convert("RGB").resize((560, 560), Image.LANCZOS)
lmask = Image.new("L", (560, 560), 0); ImageDraw.Draw(lmask).ellipse((4, 4, 556, 556), fill=255)


def render(t):
    im, v = background(t)
    if T["epi"] - 0.1 < t < T["epi"] + 1.6:  # flash rouge bref au moment du séisme
        a = 0.55 * (1 - out((t - T["epi"]) / 1.6))
        im = Image.blend(im, Image.composite(REDV, im, vign), max(0, a))
    d = ImageDraw.Draw(im, "RGBA")
    markers(d, t, v)
    if t < T["epi"]:
        a = out((t - 0.15) / 0.4) * min(1, out((T["epi"] - t) / 0.35))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        for txt, size, col, y in [("SÉISME", 150, RED, 560), ("MAGNITUDE 5,0", 76, WHITE, 740), ("LOS ANGELES · 28 NOV 2026", 42, WHITE, 850)]:
            f = F(SANS, size); ld.text(((W - ld.textlength(txt, font=f)) / 2, y), txt, font=f, fill=col + (255,))
        layer.putalpha(layer.getchannel("A").point(lambda p: int(p * a))); im.paste(layer, (0, 0), layer)
    for t0, t1, c, vid in CARDS:
        if t0 <= t < t1:
            a = min(out((t - t0) / 0.3), out((t1 - t) / 0.22))
            cc = c.copy()
            if vid:
                cc.paste(clip_frame(vid, t - t0), ((cc.width - 880) // 2, 152))
            y = int(H * (0.43 if vid else 0.56) - c.height / 2 + (1 - a) * 40)
            cc.putalpha(int(255 * a)); im.paste(cc, ((W - c.width) // 2, y), cc)
    if t < END:
        ticker(im, t)
    else:
        a = out((t - END) / 0.5)
        im.paste(BLACK, (0, 0), Image.new("L", (W, H), int(170 * a)))
        im.paste(logo, ((W - 560) // 2, 520), lmask.point(lambda p: int(p * a)))
        d = ImageDraw.Draw(im, "RGBA")
        for txt, size, col, y in [("SÉISME À LOS ANGELES", 54, WHITE, 330), ("PAS D'INCENDIE À LA RAFFINERIE", 44, RED, 405)]:
            f = F(SANS, size); d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=col + (int(255 * a),))
        if t > END + 1.0:
            y = 1150
            for line in ["SOURCES : USGS · CBS Los Angeles · Fox Weather (28/11/2026)",
                         "Déclarations : Karen Bass, Chevron, ville d'El Segundo, LAFD",
                         "Vidéos : réseaux sociaux, auteurs non identifiés",
                         "Satellite : NASA GIBS / Landsat WELD · Épicentre : position approximative"]:
                f = F(MONO, 20); d.text(((W - d.textlength(line, font=f)) / 2, y), line, font=f, fill=(215, 215, 220)); y += 36
    return im


os.makedirs(OUT + "/frames", exist_ok=True)
times = [float(x) for x in TEST.split(",")] if TEST else [i / FPS for i in range(int(TOTAL * FPS))]
for t in times:
    render(t).convert("RGB").save(f"{OUT}/frames/{int(round(t * FPS)):05d}.png")
json.dump({"T": T, "END": END, "TOTAL": TOTAL, "cards": [c[0] for c in CARDS]}, open(OUT + "/plan.json", "w"))
print("ok", len(times), round(TOTAL, 2))
