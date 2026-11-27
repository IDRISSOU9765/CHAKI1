"""SOURCE VRAI — style « survol satellite + cartes de presse ». Rendu image par image, 1080x1920, 30 i/s.
Usage : python3 sv_geo.py TIMINGS SAT_JPG TOPO_JSON PHOTO PHOTO_META LOGO FONTS_DIR OUT_DIR [TEST_TIMES]"""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

TJ, SAT, TOPO, PHOTO, PMETA, LOGO, FDIR, OUT = sys.argv[1:9]
TEST = sys.argv[9] if len(sys.argv) > 9 else ""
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


words = json.load(open(TJ))


def wt(text, n=1):
    k = 0
    for w in words:
        if w["text"].lower() == text.lower():
            k += 1
            if k == n:
                return w["start"]
    raise KeyError(text)


END = words[-1]["end"] + 0.3
TOTAL = END + 4.6
T = dict(date=wt("ce", 1), conv=wt("d'une"), attrib=wt("des", 1), lead=wt("on"), sept=wt("fin"), source=wt("cette"),
         m19=wt("monde", 2) - 0.15, cont=wt("président", 2) - 0.15, rep=wt("ces") - 0.1 if False else wt("propos", 2) - 0.2,
         persec=wt("il") - 0.1, pl=wt("des", 4) - 0.1)

# ---------- satellite (BBOX 34..60 N, -12..22 E), étalonnage sombre façon référence ----------
LAT0, LAT1, LON0, LON1 = 34.0, 60.0, -12.0, 22.0
sat = Image.open(SAT).convert("RGB")
sat = ImageEnhance.Color(sat).enhance(0.75)
sat = ImageEnhance.Brightness(sat).enhance(0.62)
sat = ImageEnhance.Contrast(sat).enhance(1.15)
SW, SH = sat.size
PXD_X, PXD_Y = SW / (LON1 - LON0), SH / (LAT1 - LAT0)

# frontières (Natural Earth 50m via world-atlas)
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
    ps = polys(g)
    keep = [p for p in ps if any(LON0 - 5 < x < LON1 + 5 and LAT0 - 5 < y < LAT1 + 5 for x, y in p[0])]
    if keep:
        countries[g.get("id")] = keep
FRANCE = [p for p in countries.get("250", []) if all(-6 < x < 10 for x, y in p[0])]  # métropole + Corse

# ---------- caméra : images clés (temps, lon, lat, largeur en degrés de longitude) ----------
PARIS = (2.3522, 48.8566)
KEYS = [(0.0, 6.0, 47.0, 20.0), (T["date"], 3.5, 46.0, 14.0), (T["conv"], 2.8, 46.2, 11.5),
        (T["lead"], 2.5, 46.4, 9.5), (T["source"], 2.4, 46.6, 8.5), (T["cont"], 2.4, 46.4, 9.5),
        (T["pl"], 2.8, 46.0, 11.5), (END, 5.0, 47.0, 18.0), (TOTAL, 5.5, 47.0, 20.0)]


def camera(t):
    for (t0, *a), (t1, *b) in zip(KEYS, KEYS[1:]):
        if t <= t1:
            u = ease((t - t0) / max(0.01, t1 - t0))
            lon = a[0] + (b[0] - a[0]) * u; lat = a[1] + (b[1] - a[1]) * u
            wd = a[2] * (b[2] / a[2]) ** u
            return lon, lat, wd
    return KEYS[-1][1:]


def view(t):
    lon, lat, wd = camera(t)
    K = math.cos(math.radians(lat))
    hd = wd * K * H / W  # hauteur en degrés de latitude
    return lon, lat, wd, hd


def proj(lon, lat, v):
    clon, clat, wd, hd = v
    return ((lon - clon) / wd * W + W / 2, (clat - lat) / hd * H + H / 2)


vign = Image.new("L", (W, H), 0)
vd = ImageDraw.Draw(vign)
for k in range(60):
    vd.rectangle((k * 9, k * 16, W - k * 9, H - k * 16), outline=int(255 * (1 - k / 60) ** 2.2), width=10)
vign = vign.filter(ImageFilter.GaussianBlur(40))
BLACK = Image.new("RGB", (W, H), (0, 0, 0))
REDV = Image.new("RGB", (W, H), (120, 10, 20))


def background(t):
    v = view(t)
    clon, clat, wd, hd = v
    x0 = (clon - wd / 2 - LON0) * PXD_X; x1 = (clon + wd / 2 - LON0) * PXD_X
    y0 = (LAT1 - (clat + hd / 2)) * PXD_Y; y1 = (LAT1 - (clat - hd / 2)) * PXD_Y
    im = sat.transform((W, H), Image.EXTENT, (x0, y0, x1, y1), Image.BILINEAR)
    d = ImageDraw.Draw(im, "RGBA")
    # France : drapeau translucide + contour
    fr_alpha = out((t - 1.2) / 1.2) * (1 - 0.55 * out((t - T["conv"]) / 1.5))
    if fr_alpha > 0:
        mask = Image.new("L", (W, H), 0); md = ImageDraw.Draw(mask)
        for p in FRANCE:
            md.polygon([proj(x, y, v) for x, y in p[0]], fill=int(70 * fr_alpha))
        xs = [proj(x, y, v)[0] for p in FRANCE for x, y in p[0]]
        a, b = min(xs), max(xs)
        flag = Image.new("RGB", (W, H), (0, 35, 149)); fd = ImageDraw.Draw(flag)
        fd.rectangle((a + (b - a) / 3, 0, a + 2 * (b - a) / 3, H), fill=(255, 255, 255))
        fd.rectangle((a + 2 * (b - a) / 3, 0, W, H), fill=(237, 41, 57))
        im.paste(flag, (0, 0), mask)
    for cid, ps in countries.items():
        for p in ps:
            pts = [proj(x, y, v) for x, y in p[0]]
            if max(q[0] for q in pts) < -50 or min(q[0] for q in pts) > W + 50:
                continue
            d.line(pts + [pts[0]], fill=(255, 255, 255, 230 if cid == "250" else 110), width=3 if cid == "250" else 2)
    im = Image.composite(BLACK, im, vign)
    return im, v


def label_box(d, x, y, text, size=24):
    f = F(MONO, size)
    tw = d.textlength(text, font=f)
    d.rectangle((x, y, x + tw + 22, y + size + 14), fill=(10, 10, 12))
    d.text((x + 11, y + 6), text, font=f, fill=WHITE)
    return tw + 22


def flag_fr(d, x, y, w=54, h=36):
    d.rectangle((x, y, x + w // 3, y + h), fill=(0, 35, 149))
    d.rectangle((x + w // 3, y, x + 2 * w // 3, y + h), fill=WHITE)
    d.rectangle((x + 2 * w // 3, y, x + w, y + h), fill=(237, 41, 57))
    d.rectangle((x, y, x + w, y + h), outline=(20, 20, 20), width=2)


def markers(d, t, v):
    a = out((t - 1.6) / 0.4)
    if a > 0:  # repère pays
        x, y = proj(-1.6, 48.0, v)
        x = min(max(x, 80), W - 160)  # repère toujours entièrement dans le cadre
        flag_fr(d, int(x - 27), int(y - 44))
        label_box(d, int(x - 62), int(y), "FRANCE", 22)
    if t > T["date"] + 0.4:  # épingle Paris
        x, y = proj(*PARIS, v)
        s = out((t - T["date"] - 0.4) / 0.3)
        r = 16 * s
        d.ellipse((x - r, y - 2 * r, x + r, y), fill=WHITE)
        d.ellipse((x - r * 0.45, y - 1.45 * r, x + r * 0.45, y - 0.55 * r), fill=RED)
        d.polygon([(x - r * 0.7, y - r * 0.6), (x + r * 0.7, y - r * 0.6), (x, y + r * 0.6)], fill=WHITE)
        if s > 0.9:
            label_box(d, int(x + 22), int(y - 30), "PARIS", 22)


# ---------- cartes de presse ----------
photo = Image.open(PHOTO).convert("RGB")
pm = json.load(open(PMETA))
cw = int(photo.height * 0.8)
photo_sq = photo.crop((int(photo.width * 0.43) - cw // 2, 0, int(photo.width * 0.43) + cw // 2, cw)).resize((300, 300), Image.LANCZOS)
CREDIT = f"Photo : {pm['creator']} · CC BY {pm.get('license_version') or ''} · Wikimedia Commons"


def wrap_rich(d, text, font, maxw):
    """text avec [[...]] = surligné. Retourne lignes de segments (mot, surligné)."""
    toks, hl = [], False
    for part in text.replace("[[", "\x01").replace("]]", "\x02").split(" "):
        if "\x01" in part:
            hl = True
        toks.append((part.replace("\x01", "").replace("\x02", ""), hl))
        if "\x02" in part:
            hl = False
    lines, cur, cw_ = [], [], 0
    for tok in toks:
        tw = d.textlength(tok[0] + " ", font=font)
        if cw_ + tw > maxw and cur:
            lines.append(cur); cur, cw_ = [], 0
        cur.append(tok); cw_ += tw
    return lines + [cur]


def card(header, date, body, foot, body_size=46, with_photo=False, mono_tag=None, kicker=None):
    CWD = 900
    tmp = Image.new("RGB", (10, 10)); td = ImageDraw.Draw(tmp)
    fb = F(SERIF, body_size)
    lines = wrap_rich(td, body, fb, CWD - 80) if body else []
    lh = int(body_size * 1.28)
    hh = 70 + (52 if kicker else 0) + (320 if with_photo else 0) + len(lines) * lh + (70 if mono_tag and not with_photo else 0) + 90
    im = Image.new("RGBA", (CWD, hh), PAPER + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, CWD, 62), fill=(14, 14, 18))
    d.ellipse((22, 24, 36, 38), fill=RED)
    d.text((50, 16), header, font=F(SANS, 28), fill=WHITE)
    if date:
        f = F(MONO, 22); d.text((CWD - d.textlength(date, font=f) - 22, 20), date, font=f, fill=(200, 200, 205))
    y = 90
    if kicker:  # petite étiquette rouge : type d'information · statut
        d.text((40, 84), kicker, font=F(MONO, 22), fill=RED)
        y += 52
    if with_photo:
        im.paste(photo_sq, (40, y)); d.rectangle((40, y, 340, y + 300), outline=(30, 30, 30), width=2)
        d.text((370, y + 30), "Jordan Bardella", font=F(SANS, 44), fill=INK)
        d.text((370, y + 92), "Président du", font=F(SERIF, 34), fill=GREY)
        d.text((370, y + 134), "Rassemblement national", font=F(SERIF, 34), fill=GREY)
        if mono_tag:
            label_box(d, 370, y + 210, mono_tag, 24)
        y += 330
    for line in lines:
        x = 40
        for word, hl in line:
            tw = d.textlength(word + " ", font=fb)
            if hl:
                d.rectangle((x - 4, y + 4, x + d.textlength(word, font=fb) + 6, y + body_size + 8), fill=(244, 160, 168))
            d.text((x, y), word, font=fb, fill=INK)
            x += tw
        y += lh
    if mono_tag and not with_photo:
        label_box(d, 40, y + 10, mono_tag, 24); y += 70
    d.text((40, hh - 52), foot, font=F(MONO, 19), fill=GREY)
    return im


CARDS = [  # (début, fin, image)
    (T["date"], T["conv"], card("LE MONDE · MEDIAPART", "26 NOV 2026",
        "Les deux médias publient [[de nouveaux extraits]] d'une conversation attribuée à Jordan Bardella.",
        "Résumé SOURCE VRAI · d'après franceinfo/AFP et RTS", kicker="RÉVÉLATION · PARIS")),
    (T["conv"], T["attrib"], card("CONVERSATION FACEBOOK", "2013",
        "Une conversation Messenger de 2013, [[certifiée par un huissier]].",
        "Selon Le Monde et Mediapart · via franceinfo/AFP", 52, kicker="DOCUMENT · CERTIFIÉ PAR HUISSIER")),
    (T["attrib"], T["lead"], card("PORTRAIT", "", "", CREDIT, with_photo=True, mono_tag="17 ANS EN 2013", kicker="PERSONNALITÉ MISE EN CAUSE")),
    (T["lead"] + 0.6, T["sept"], card("MESSAGE ATTRIBUÉ", "2013",
        "« [[Ce sont les sionistes qui sont à la tête des banques]] »",
        "Cité par Le Monde et Mediapart · attribution contestée", 58, kicker="MESSAGE ATTRIBUÉ · CONTESTÉ")),
    (T["sept"], T["source"], card("CHRONOLOGIE", "2026",
        "[[28 septembre]] : première enquête de Mediapart. [[26 novembre]] : nouveaux extraits publiés avec Le Monde.",
        "D'après la RTS, 26 nov. 2026", kicker="CHRONOLOGIE · 2 ENQUÊTES")),
    (T["source"], T["m19"], card("LA SOURCE", "",
        "[[Un ancien camarade de lycée]] accepte la publication de nouveaux extraits.",
        "Selon Mediapart · via la RTS", 50, kicker="TÉMOIGNAGE · SELON MEDIAPART")),
    (T["m19"], T["cont"], card("LE MONDE", "26 NOV 2026",
        "[[19 éléments concordants]] entre ces messages et ses déclarations publiques, ses tweets et ses livres.",
        "Analyse du Monde, citée par la RTS", 48, kicker="ANALYSE DE PRESSE")),
    (T["cont"], T["rep"], card("SA RÉPONSE", "", "", CREDIT, with_photo=True, mono_tag="CONTESTE ÊTRE L'AUTEUR", kicker="DÉMENTI")),
    (T["rep"], T["persec"], card("JORDAN BARDELLA", "26 NOV 2026",
        "« Ces propos ne correspondent [[ni à mes idées, ni à mes valeurs, ni à mes convictions]], hier comme aujourd'hui. »",
        "Déclaration citée par franceinfo/AFP", 48, kicker="DÉCLARATION OFFICIELLE")),
    (T["persec"], T["pl"], card("JORDAN BARDELLA", "26 NOV 2026",
        "Il dénonce « [[une entreprise de persécution]] ».", "Déclaration citée par franceinfo/AFP", 58, kicker="DÉCLARATION OFFICIELLE")),
    (T["pl"], END, card("PROCÉDURES", "",
        "Poursuites engagées pour [[faux, usage de faux et diffamation]]. Aucune décision de justice à ce jour.",
        "Déclaration de J. Bardella sur X, citée par la RTS", 50, kicker="PROCÉDURE JUDICIAIRE · EN COURS")),
]

logo = Image.open(LOGO).convert("RGB").resize((560, 560), Image.LANCZOS)
lmask = Image.new("L", (560, 560), 0); ImageDraw.Draw(lmask).ellipse((4, 4, 556, 556), fill=255)


TICKER = ("LE MONDE ET MEDIAPART PUBLIENT DE NOUVEAUX EXTRAITS DE MESSAGES DE 2013   •   "
          "JORDAN BARDELLA CONTESTE FORMELLEMENT EN ÊTRE L'AUTEUR   •   "
          "DES POURSUITES ENGAGÉES POUR FAUX, USAGE DE FAUX ET DIFFAMATION   •   "
          "AUCUNE DÉCISION DE JUSTICE À CE JOUR   •   ")
TY, TH = 1408, 64


def ticker(im, t):
    a = out((t - 0.6) / 0.4)
    if a <= 0:
        return
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle((0, TY, W, TY + TH), fill=(10, 10, 14, int(235 * a)))
    f = F(SANS, 30)
    tw = d.textlength(TICKER, font=f)
    x = 200 - ((t * 150) % tw)  # défilement continu, 150 px/s
    strip = Image.new("RGBA", (W, TH), (0, 0, 0, 0)); sd = ImageDraw.Draw(strip)
    while x < W:
        sd.text((x, 14), TICKER, font=f, fill=(255, 255, 255, int(255 * a)))
        x += tw
    im.paste(strip, (0, TY), strip)
    d.rectangle((0, TY, 170, TY + TH), fill=RED + (int(255 * a),))
    d.text((34, TY + 12), "INFO", font=F(SANS, 36), fill=(255, 255, 255, int(255 * a)))
    d.polygon([(170, TY), (190, TY + TH // 2), (170, TY + TH)], fill=RED + (int(255 * a),))


def render(t):
    im, v = background(t)
    d = ImageDraw.Draw(im, "RGBA")
    if T["lead"] <= t < T["sept"]:  # vignette rouge (alerte) pendant la citation
        a = min(out((t - T["lead"]) / 0.5), out((T["sept"] - t) / 0.4))
        im = Image.blend(im, Image.composite(REDV, im, vign), 0.7 * a); d = ImageDraw.Draw(im, "RGBA")
    markers(d, t, v)
    if t < T["date"]:  # titre d'ouverture
        a = out((t - 0.15) / 0.4) * min(1, out((T["date"] - t) / 0.35))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        for txt, size, col, y in [("AFFAIRE", 70, WHITE, 640), ("BARDELLA", 150, RED, 720), ("LES MESSAGES DE 2013", 50, WHITE, 900)]:
            f = F(SANS, size); ld.text(((W - ld.textlength(txt, font=f)) / 2, y), txt, font=f, fill=col + (255,))
        layer.putalpha(layer.getchannel("A").point(lambda p: int(p * a)))
        im.paste(layer, (0, 0), layer)
    for t0, t1, c in CARDS:
        if t0 <= t < t1:
            a = min(out((t - t0) / 0.3), out((t1 - t) / 0.22))
            y = int(H * 0.56 - c.height / 2 + (1 - a) * 40)
            cc = c.copy(); cc.putalpha(int(255 * a))
            im.paste(cc, ((W - c.width) // 2, y), cc)
    if t < END:
        ticker(im, t)
    if t >= END:  # carton final SOURCE VRAI
        a = out((t - END) / 0.5)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, int(170 * a)))
        im.paste(layer, (0, 0), layer)
        lg = logo.copy(); m = lmask.point(lambda p: int(p * a))
        im.paste(lg, ((W - 560) // 2, 520), m)
        d = ImageDraw.Draw(im, "RGBA")
        for txt, size, col, y in [("RESTE UNE QUESTION :", 46, WHITE, 300), ("QUE DIRA LA JUSTICE ?", 64, RED, 360)]:
            f = F(SANS, size); d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=col + (int(255 * a),))
        if t > END + 1.0:
            y = 1150
            for line in ["SOURCES : Le Monde, Mediapart (26/11/2026) · franceinfo/AFP · RTS",
                         "Messages attribués et contestés par Jordan Bardella.", "Aucune décision de justice à ce jour.",
                         "Satellite : NASA Blue Marble · Frontières : Natural Earth", CREDIT]:
                f = F(MONO, 20); d.text(((W - d.textlength(line, font=f)) / 2, y), line, font=f, fill=(215, 215, 220))
                y += 36
    return im


os.makedirs(OUT + "/frames", exist_ok=True)
times = [float(x) for x in TEST.split(",")] if TEST else [i / FPS for i in range(int(TOTAL * FPS))]
for t in times:
    render(t).convert("RGB").save(f"{OUT}/frames/{int(round(t * FPS)):05d}.png")
json.dump({"T": T, "END": END, "TOTAL": TOTAL}, open(OUT + "/plan.json", "w"))
print("ok", len(times), "images", round(TOTAL, 2), "s")
