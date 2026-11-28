"""SOURCE VRAI — AES numérique & poste. Style validé : survol satellite + cartes de presse + bandeau INFO.
Usage : python3 sv_aes.py BUILD_DIR SAT_JPG TOPO CLIP LOGO FONTS_DIR OUT_DIR [TEMPS_TEST]"""
import json, math, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

BD, SAT, TOPO, CLIP, LOGO, FDIR, OUT = sys.argv[1:8]
TEST = sys.argv[8] if len(sys.argv) > 8 else ""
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


TL = json.load(open(f"{BD}/timeline.json"))["timeline"]
words = json.load(open(f"{BD}/words.json"))
END = TL[-1]["end"] + 0.25
TOTAL = END + 4.8


def wt(text, n=1, kind="voice"):
    k = 0
    for w in words:
        if w["kind"] == kind and w["text"].lower() == text.lower():
            k += 1
            if k == n:
                return w["start"]
    raise KeyError(text)


SOT = {s["kind"]: s for s in TL if s["kind"].startswith("sot")}
T = dict(ce=wt("ce"), selon=wt("selon"), num=wt("côté", 1), post=wt("côté", 2), neg=wt("les", 3),
         comite=wt("un"), reste=wt("reste"))

# ---------- satellite Sahel (BBOX -14..40 N, -22..26 E) ----------
LAT0, LAT1, LON0, LON1 = -14.0, 40.0, -22.0, 26.0
sat = Image.open(SAT).convert("RGB")
sat = ImageEnhance.Color(sat).enhance(0.8)
sat = ImageEnhance.Brightness(sat).enhance(0.6)
sat = ImageEnhance.Contrast(sat).enhance(1.15)
SW, SH = sat.size
PXD_X, PXD_Y = SW / (LON1 - LON0), SH / (LAT1 - LAT0)

topo = json.load(open(TOPO))
sx, sy = topo["transform"]["scale"]; tx, ty = topo["transform"]["translate"]
arcs = []
for arc in topo["arcs"]:
    x = y = 0; pts = []
    for dx, dy in arc:
        x += dx; y += dy; pts.append((x * sx + tx, y * sy + ty))
    arcs.append(pts)


def ring(idx):
    pts = []
    for i in idx:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(a if not pts else a[1:])
    return pts


def polys(g):
    if g["type"] == "Polygon":
        return [[ring(r) for r in g["arcs"]]]
    if g["type"] == "MultiPolygon":
        return [[ring(r) for r in p] for p in g["arcs"]]
    return []


countries = {}
for g in topo["objects"]["countries"]["geometries"]:
    keep = [p for p in polys(g) if any(LON0 - 6 < x < LON1 + 6 and LAT0 - 6 < y < LAT1 + 6 for x, y in p[0])]
    if keep:
        countries[g.get("id")] = keep
AES = {"466": "mali", "854": "burkina", "562": "niger"}


def flag_img(kind, w, h):
    im = Image.new("RGB", (max(2, w), max(2, h))); d = ImageDraw.Draw(im)
    if kind == "mali":
        for k, c in enumerate([(20, 181, 58), (252, 209, 22), (206, 17, 38)]):
            d.rectangle((k * w / 3, 0, (k + 1) * w / 3, h), fill=c)
    elif kind == "burkina":
        d.rectangle((0, 0, w, h / 2), fill=(239, 43, 45)); d.rectangle((0, h / 2, w, h), fill=(0, 158, 73))
        r = min(w, h) * 0.12; cx, cy = w / 2, h / 2
        pts = [(cx + (r if i % 2 == 0 else r * 0.4) * math.sin(i * math.pi / 5), cy - (r if i % 2 == 0 else r * 0.4) * math.cos(i * math.pi / 5)) for i in range(10)]
        d.polygon(pts, fill=(252, 209, 22))
    else:  # niger
        for k, c in enumerate([(224, 82, 6), (255, 255, 255), (13, 176, 43)]):
            d.rectangle((0, k * h / 3, w, (k + 1) * h / 3), fill=c)
        r = min(w, h) * 0.1; d.ellipse((w / 2 - r, h / 2 - r, w / 2 + r, h / 2 + r), fill=(224, 82, 6))
    return im


CITIES = {"BAMAKO": (-8.0029, 12.6392), "OUAGADOUGOU": (-1.5197, 12.3714), "NIAMEY": (2.1254, 13.5116)}
KEYS = [(0.0, -1.0, 13.5, 34.0), (T["ce"], -2.5, 13.0, 26.0), (T["selon"], -1.6, 12.6, 15.0),
        (T["num"], -2.0, 13.4, 22.0), (SOT["sot1"]["start"], -4.5, 13.0, 18.0), (SOT["sot2"]["start"], -1.8, 12.8, 14.0),
        (T["comite"], -2.0, 13.4, 22.0), (END, -1.0, 13.5, 30.0), (TOTAL, -1.0, 13.5, 33.0)]


def view(t):
    for (t0, *a), (t1, *b) in zip(KEYS, KEYS[1:]):
        if t <= t1:
            u = ease((t - t0) / max(0.01, t1 - t0))
            lon = a[0] + (b[0] - a[0]) * u; lat = a[1] + (b[1] - a[1]) * u; wd = a[2] * (b[2] / a[2]) ** u
            break
    else:
        lon, lat, wd = KEYS[-1][1:]
    hd = wd * math.cos(math.radians(lat)) * H / W
    return lon, lat, wd, hd


def proj(lon, lat, v):
    clon, clat, wd, hd = v
    return ((lon - clon) / wd * W + W / 2, (clat - lat) / hd * H + H / 2)


vign = Image.new("L", (W, H), 0); vd = ImageDraw.Draw(vign)
for k in range(60):
    vd.rectangle((k * 9, k * 16, W - k * 9, H - k * 16), outline=int(255 * (1 - k / 60) ** 2.2), width=10)
vign = vign.filter(ImageFilter.GaussianBlur(40))
BLACK = Image.new("RGB", (W, H), (0, 0, 0))


def background(t):
    v = view(t); clon, clat, wd, hd = v
    box = ((clon - wd / 2 - LON0) * PXD_X, (LAT1 - (clat + hd / 2)) * PXD_Y,
           (clon + wd / 2 - LON0) * PXD_X, (LAT1 - (clat - hd / 2)) * PXD_Y)
    im = sat.transform((W, H), Image.EXTENT, box, Image.BILINEAR)
    a = out((t - 1.0) / 1.2)
    if a > 0:
        for cid, kind in AES.items():
            mask = Image.new("L", (W, H), 0); md = ImageDraw.Draw(mask)
            pts_all = []
            for p in countries[cid]:
                pts = [proj(x, y, v) for x, y in p[0]]; pts_all += pts
                md.polygon(pts, fill=int(85 * a))
            xs = [q[0] for q in pts_all]; ys = [q[1] for q in pts_all]
            x0, y0 = int(min(xs)), int(min(ys)); fw, fh = int(max(xs) - x0), int(max(ys) - y0)
            if fw > 2 and fh > 2:
                fl = flag_img(kind, fw, fh)
                layer = Image.new("RGB", (W, H)); layer.paste(fl, (x0, y0))
                im.paste(layer, (0, 0), mask)
    d = ImageDraw.Draw(im, "RGBA")
    for cid, ps in countries.items():
        for p in ps:
            pts = [proj(x, y, v) for x, y in p[0]]
            if max(q[0] for q in pts) < -50 or min(q[0] for q in pts) > W + 50:
                continue
            d.line(pts + [pts[0]], fill=(255, 255, 255, 230 if cid in AES else 100), width=3 if cid in AES else 2)
    return Image.composite(BLACK, im, vign), v


def label_box(d, x, y, text, size=22):
    f = F(MONO, size); tw = d.textlength(text, font=f)
    d.rectangle((x, y, x + tw + 22, y + size + 14), fill=(10, 10, 12)); d.text((x + 11, y + 6), text, font=f, fill=WHITE)
    return tw + 22


def pins(d, t, v):
    for k, (name, (lon, lat)) in enumerate(CITIES.items()):
        s = out((t - 1.8 - 0.35 * k) / 0.3)
        if s <= 0:
            continue
        x, y = proj(lon, lat, v); r = 15 * s
        d.ellipse((x - r, y - 2 * r, x + r, y), fill=WHITE)
        d.ellipse((x - r * .45, y - 1.45 * r, x + r * .45, y - .55 * r), fill=RED)
        d.polygon([(x - r * .7, y - r * .6), (x + r * .7, y - r * .6), (x, y + r * .6)], fill=WHITE)
        if s > 0.9:
            f = F(MONO, 20); tw = d.textlength(name, font=f)
            lx = min(max(x - tw / 2 - 11, 20), W - tw - 42)
            label_box(d, int(lx), int(y + 14), name, 20)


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
        if (cw + tw > maxw and cur) or tok[0] == "\n":
            lines.append(cur); cur, cw = [], 0
            if tok[0] == "\n":
                continue
        cur.append(tok); cw += tw
    return lines + [cur]


def card(header, date, body, foot, size=46, kicker=None, video=False):
    CWD = 960 if video else 900
    td = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    fb = F(SERIF, size)
    lines = wrap_rich(td, body, fb, CWD - 80) if body else []
    lh = int(size * 1.28)
    hh = 70 + (52 if kicker else 0) + (540 if video else 0) + len(lines) * lh + 90
    im = Image.new("RGBA", (CWD, hh), PAPER + (255,)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, CWD, 62), fill=(14, 14, 18)); d.ellipse((22, 24, 36, 38), fill=RED)
    d.text((50, 16), header, font=F(SANS, 28), fill=WHITE)
    if date:
        f = F(MONO, 22); d.text((CWD - d.textlength(date, font=f) - 22, 20), date, font=f, fill=(200, 200, 205))
    y = 90
    if kicker:
        d.text((40, 84), kicker, font=F(MONO, 22), fill=RED); y += 52
    if video:
        y += 540  # zone vidéo remplie à chaque image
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


S1, S2 = SOT["sot1"], SOT["sot2"]
CARDS = [
    (T["ce"], T["selon"], card("OUAGADOUGOU", "27 NOV 2026",
        "Les ministres du Burkina Faso, du Mali et du Niger réunis autour d'une [[convention-cadre de coopération]].",
        "D'après Burkina24, SIG et Wakat Séra · 27/11/2026", 46, kicker="RÉUNION MINISTÉRIELLE AES")),
    (T["selon"], T["num"], card("SIG · GOUVERNEMENT DU BURKINA", "27 NOV 2026",
        "« Les trois pays ont procédé à la [[signature]] de la Convention-cadre. »",
        "Burkina24 évoque la « validation » du projet", 50, kicker="DÉCLARATION OFFICIELLE · VERSIONS DIVERGENTES")),
    (T["num"], T["post"], card("VOLET NUMÉRIQUE", "",
        "[[Partage des infrastructures]] · [[Cybersécurité]] · [[Intelligence artificielle]] · Innovation et formation",
        "Contenu selon le SIG et Wakat Séra", 50, kicker="CONTENU DE LA CONVENTION")),
    (T["post"], S1["start"], card("VOLET POSTAL", "",
        "Plateforme [[PosTransfer]] · Interconnexion des réseaux · Commerce électronique · [[Timbres communs AES]]",
        "Contenu selon le SIG et Wakat Séra", 50, kicker="CONTENU DE LA CONVENTION")),
    (S1["start"], S1["end"], card("BF1 · LE 19H", "27 NOV 2026",
        "[[Alhamdou Ag Ilyene]], ministre malien de la Communication et de l'Économie numérique",
        "Images : BF1", 38, kicker="DÉCLARATION · MALI", video=True)),
    (S1["end"], S2["start"], card("OBJECTIF COMMUN", "",
        "Négocier ensemble avec [[les géants du secteur]]", "Selon les ministres de l'AES", 56, kicker="STRATÉGIE")),
    (S2["start"], S2["end"], card("BF1 · LE 19H", "27 NOV 2026",
        "[[Aminata Zerbo/Sabané]], ministre burkinabè de la Transition digitale et des Postes",
        "Images : BF1", 38, kicker="DÉCLARATION · BURKINA FASO", video=True)),
    (T["comite"], T["reste"], card("SUIVI", "",
        "Un [[comité technique AES]] de coopération numérique et postale suivra la mise en œuvre.",
        "Selon le SIG", 50, kicker="MISE EN ŒUVRE")),
    (T["reste"], END, card("LA QUESTION", "",
        "Quand ces projets changeront-ils [[le quotidien des populations]] ?", "SOURCE VRAI", 56, kicker="À SUIVRE")),
]
VIDEO = {S1["start"]: S1, S2["start"]: S2}
CLIPSRC = {"sot1": 0.0, "sot2": 46.3}


def clip_frame(kind, tt):
    p = f"{OUT}/clip_{kind}_{int(round(tt * 30)):05d}.jpg"
    if not os.path.exists(p):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{CLIPSRC[kind] + tt:.3f}", "-i", CLIP, "-frames:v", "1",
                        "-vf", "scale=880:-2", p], check=True)
    return Image.open(p).convert("RGB")


TICKER = ("BURKINA FASO, MALI ET NIGER : UNE CONVENTION-CADRE SUR LE NUMÉRIQUE ET LA POSTE   •   "
          "CYBERSÉCURITÉ, IA ET PARTAGE DES INFRASTRUCTURES AU PROGRAMME   •   "
          "PLATEFORME POSTRANSFER ET TIMBRES COMMUNS AES   •   UN COMITÉ TECHNIQUE AES POUR LE SUIVI   •   ")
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
    im, v = background(t); d = ImageDraw.Draw(im, "RGBA")
    pins(d, t, v)
    if t < T["ce"]:  # titre d'ouverture
        a = out((t - 0.15) / 0.4) * min(1, out((T["ce"] - t) / 0.35))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        for txt, size, col, y in [("AES", 170, RED, 560), ("NUMÉRIQUE & POSTE", 62, WHITE, 770), ("UN CADRE COMMUN", 48, WHITE, 860)]:
            f = F(SANS, size); ld.text(((W - ld.textlength(txt, font=f)) / 2, y), txt, font=f, fill=col + (255,))
        layer.putalpha(layer.getchannel("A").point(lambda p: int(p * a))); im.paste(layer, (0, 0), layer)
    for t0, t1, c in CARDS:
        if t0 <= t < t1:
            a = min(out((t - t0) / 0.3), out((t1 - t) / 0.22))
            cc = c.copy()
            if t0 in VIDEO:
                kind = VIDEO[t0]["kind"]
                fr = clip_frame(kind, t - t0)
                cc.paste(fr, ((cc.width - fr.width) // 2, 152))
            y = int(H * (0.465 if t0 in VIDEO else 0.56) - c.height / 2 + (1 - a) * 40)
            cc.putalpha(int(255 * a)); im.paste(cc, ((W - c.width) // 2, y), cc)
    if t < END:
        ticker(im, t)
    else:
        a = out((t - END) / 0.5)
        im.paste(Image.new("RGBA", (W, H), (0, 0, 0, int(170 * a))), (0, 0), Image.new("L", (W, H), int(170 * a)))
        im.paste(logo, ((W - 560) // 2, 520), lmask.point(lambda p: int(p * a)))
        d = ImageDraw.Draw(im, "RGBA")
        for txt, size, col, y in [("AES : NUMÉRIQUE & POSTE", 52, WHITE, 330), ("UN CADRE COMMUN", 52, RED, 400)]:
            f = F(SANS, size); d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=col + (int(255 * a),))
        if t > END + 1.0:
            y = 1150
            for line in ["SOURCES : SIG (gouvernement du Burkina Faso) · Burkina24 · Wakat Séra",
                         "Signature selon le SIG ; « validation » selon Burkina24.",
                         "Images : BF1 · Musique : fournie par la production",
                         "Satellite : NASA Blue Marble · Frontières : Natural Earth"]:
                f = F(MONO, 20); d.text(((W - d.textlength(line, font=f)) / 2, y), line, font=f, fill=(215, 215, 220)); y += 36
    return im


os.makedirs(OUT + "/frames", exist_ok=True)
times = [float(x) for x in TEST.split(",")] if TEST else [i / FPS for i in range(int(TOTAL * FPS))]
for t in times:
    render(t).convert("RGB").save(f"{OUT}/frames/{int(round(t * FPS)):05d}.png")
json.dump({"T": T, "END": END, "TOTAL": TOTAL, "cards": [c[0] for c in CARDS]}, open(OUT + "/plan.json", "w"))
print("ok", len(times), round(TOTAL, 2))
