"""Montage « JT moderne » plein écran, image par image (Pillow) : 1080x1920, 30 i/s.
Usage : python3 jt.py TIMINGS_JSON PHOTO PHOTO_META_JSON FONT OUT_DIR"""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

TJ, PHOTO, META, FONT, OUT = sys.argv[1:6]
W, H, FPS = 1080, 1920, 30
NAVY, NAVY2, RED, WHITE, GREY, PAPER, INK = (8, 20, 43), (18, 40, 78), (230, 57, 70), (255, 255, 255), (185, 197, 215), (244, 241, 234), (20, 20, 24)
words = json.load(open(TJ))
END_VOICE = words[-1]["end"] + 0.25
TOTAL = END_VOICE + 4.5
os.makedirs(OUT + "/frames", exist_ok=True)
_fc = {}


def F(s):
    if s not in _fc:
        _fc[s] = ImageFont.truetype(FONT, s)
    return _fc[s]


def ease(u):
    u = max(0.0, min(1.0, u)); return 1 - (1 - u) ** 3


def back(u):  # léger dépassement (pop mesuré)
    u = max(0.0, min(1.0, u)); c = 1.4; return 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2


def wt(text, n=1):
    """instant de début du n-ième mot égal à `text`."""
    k = 0
    for w in words:
        if w["text"].lower().strip("«»") == text.lower():
            k += 1
            if k == n:
                return w["start"]
    raise KeyError(text)


# --- photo plein écran (recadrage 9:16 centré sur le visage) ---
meta = json.load(open(META))
ph = Image.open(PHOTO).convert("RGB")
cw = int(ph.height * 9 / 16)
cx = int(ph.width * 0.43)
ph = ph.crop((max(0, cx - cw // 2), 0, max(0, cx - cw // 2) + cw, ph.height)).resize((W, H), Image.LANCZOS)
grad = Image.new("L", (1, H))
for y in range(H):
    bottom = max(0, (y - H * 0.45) / (H * 0.55)) ** 1.3
    top = max(0, (380 - y) / 380) ** 1.5 * 0.85
    grad.putpixel((0, y), int(255 * max(bottom, top)))
grad = grad.resize((W, H))
shade = Image.new("RGB", (W, H), NAVY)
CREDIT = f"Photo : {meta['creator']} · CC BY {meta.get('license_version') or ''} · Wikimedia Commons"

# fond « plateau » : dégradé bleu nuit + trame de points discrète
studio = Image.new("RGB", (W, H), NAVY)
d0 = ImageDraw.Draw(studio)
for y in range(0, H, 6):
    c = int(8 + 14 * (1 - abs(y - H * 0.4) / H))
    d0.line([(0, y), (W, y)], fill=(c, c + 14, c + 38), width=6)
for x in range(30, W, 60):
    for y in range(30, H, 60):
        d0.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(30, 52, 92))


def photo_frame(t, t0, t1, zoom_in=True):
    u = (t - t0) / max(0.1, t1 - t0)
    z = 1.0 + (0.08 * u if zoom_in else 0.08 * (1 - u))
    w2, h2 = int(W * z), int(H * z)
    im = ph.resize((w2, h2), Image.BILINEAR).crop(((w2 - W) // 2, (h2 - H) // 3, (w2 - W) // 2 + W, (h2 - H) // 3 + H))
    im = Image.composite(shade, im, grad)
    d = ImageDraw.Draw(im)
    d.text((40, 1385), CREDIT, font=F(22), fill=(210, 215, 225))
    return im


def bug(d):  # repère permanent en haut à gauche (sujet + statut)
    d.rectangle((40, 150, 52, 230), fill=RED)
    d.text((66, 150), "AFFAIRE DES MESSAGES DE 2013", font=F(30), fill=WHITE)
    d.text((66, 192), "Accusations contestées · Le Monde, Mediapart, AFP", font=F(22), fill=GREY)


def tag(d, x, y, text, size=40, fill=RED, color=WHITE, u=1.0):
    if u <= 0:
        return
    f = F(size)
    tw = d.textlength(text, font=f)
    w = int((tw + 40) * u)
    d.rectangle((x, y, x + w, y + int(size * 1.6)), fill=fill)
    if u > 0.6:
        d.text((x + 20, y + int(size * 0.25)), text, font=f, fill=color)


def big_lines(d, lines, x, y, size, t, t0, color=WHITE, gap=1.12, stagger=0.12):
    f = F(size)
    for k, line in enumerate(lines):
        u = ease((t - t0 - k * stagger) / 0.35)
        if u <= 0:
            continue
        col = color if isinstance(color, tuple) and len(color) == 3 else color[k]
        layer = Image.new("RGBA", (W, int(size * 1.4)), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((0, 0), line, font=f, fill=col + (int(255 * u),))
        d._image.paste(layer, (x + int((1 - u) * 60), y + k * int(size * gap)), layer)


def words_between(t0, t1):
    return [w for w in words if w["start"] >= t0 - 0.01 and w["start"] < t1]


def kinetic_quote(im, d, t, t0, t1, label, foot, size=74, color=WHITE):
    """Citation qui s'écrit mot par mot, calée sur la voix."""
    tag(d, 60, 330, label, 34, u=ease((t - t0) / 0.3))
    ws = words_between(t0, t1)
    f = F(size)
    x, y = 70, 600
    d.text((50, 390), "«", font=F(170), fill=RED)
    for w in ws:
        txt = w["text"] + ("," if w["pause"] == 1.0 else "")
        tw = d.textlength(txt + " ", font=f)
        if x + tw > W - 80:
            x, y = 70, y + int(size * 1.22)
        if t >= w["start"] - 0.05:
            u = ease((t - w["start"] + 0.05) / 0.18)
            layer = Image.new("RGBA", (int(tw) + 10, int(size * 1.4)), (0, 0, 0, 0))
            ImageDraw.Draw(layer).text((0, 0), txt, font=f, fill=color + (int(255 * u),))
            im.paste(layer, (int(x), int(y + (1 - u) * 18)), layer)
        x += tw
    if t > t1 - 0.2:
        d.text((70, y + int(size * 1.6)), foot, font=F(30), fill=GREY)


T = {k: wt(v) for k, v in {"date": "jeudi", "conv": "d'une", "attrib": "des", "quote_lead": "on",
                            "quote": "sont", "sept": "fin", "source": "cette", "monde19": "affirme",
                            "conteste": "conteste", "rep": "ces", "persec": "dénonce", "plaintes": "plaintes"}.items()}
T["date"] = wt("ce", 1); T["attrib"] = wt("messages") - 0.25; T["quote"] = wt("ce", 2)
T["monde19"] = wt("monde", 2) - 0.2; T["conteste"] = wt("président", 2) - 0.2; T["rep"] = wt("propos", 2) - 0.2
T["source"] = wt("cette"); T["sept"] = wt("fin"); T["persec"] = wt("il") - 0.1; T["plaintes"] = wt("des", 4) - 0.1
SEG = [0.0, T["date"], T["conv"], T["quote_lead"], T["sept"], T["source"], T["monde19"], T["conteste"],
       T["rep"], T["plaintes"], END_VOICE, TOTAL]
json.dump({"segments": SEG, "no_captions": [[T["quote_lead"], T["sept"]], [T["rep"], T["plaintes"]]]},
          open(OUT + "/plan.json", "w"))


def render(t):
    if t < SEG[1]:  # 1. photo plein écran + titre
        im = photo_frame(t, 0, SEG[1]); d = ImageDraw.Draw(im)
        tag(d, 60, 980, "NOUVELLES RÉVÉLATIONS", 46, u=ease((t - 0.2) / 0.3))
        big_lines(d, ["JORDAN", "BARDELLA"], 60, 1080, 120, t, 0.45)
        return im
    im = studio.copy(); d = ImageDraw.Draw(im); d._image = im
    if t < SEG[2]:  # 2. date + médias
        t0 = SEG[1]
        s = back((t - t0) / 0.45)
        f = F(int(230 * max(0.01, s)))
        d.text((60, 560), "26.11", font=f, fill=WHITE)
        d.text((70, 830), "JEUDI 26 NOVEMBRE 2026", font=F(40), fill=GREY)
        tag(d, 60, 960, "LE MONDE", 56, fill=WHITE, color=INK, u=ease((t - wt("monde") + 0.1) / 0.3))
        d.text((420, 965), "×", font=F(70), fill=RED) if t > wt("et") else None
        tag(d, 520, 960, "MEDIAPART", 56, fill=WHITE, color=INK, u=ease((t - wt("mediapart") + 0.1) / 0.3))
        big_lines(d, ["publient de", "nouveaux extraits"], 60, 1130, 62, t, wt("publient"), color=WHITE)
    elif t < SEG[3]:  # 3. coupure de presse + tampon huissier + 17 ans
        t0 = SEG[2]
        u = ease((t - t0) / 0.4)
        paper = Image.new("RGBA", (920, 640), PAPER + (255,))
        pd = ImageDraw.Draw(paper)
        pd.text((50, 50), "CONVERSATION FACEBOOK", font=F(30), fill=(120, 120, 130))
        pd.text((50, 100), "MESSENGER · 2013", font=F(64), fill=INK)
        for k in range(6):
            pd.rectangle((50, 220 + k * 52, 50 + (820 if k % 3 else 560), 240 + k * 52), fill=(205, 203, 196))
        if t > wt("huissier") - 0.1:
            s = back((t - wt("huissier") + 0.1) / 0.3)
            st = Image.new("RGBA", (560, 150), (0, 0, 0, 0)); sd = ImageDraw.Draw(st)
            sd.rectangle((5, 5, 555, 145), outline=RED + (235,), width=10)
            sd.text((40, 22), "CERTIFIÉE PAR", font=F(40), fill=RED + (235,))
            sd.text((40, 72), "HUISSIER", font=F(58), fill=RED + (235,))
            st = st.rotate(-8, expand=True, resample=Image.BICUBIC)
            st = st.resize((max(1, int(st.width * (2 - s))), max(1, int(st.height * (2 - s)))))
            paper.alpha_composite(st, (max(0, 460 - st.width // 2), max(0, 490 - st.height // 2)))
        paper = paper.rotate(2 * (1 - u) - 1.5, expand=True, resample=Image.BICUBIC)
        im.paste(paper, (int(80 - (1 - u) * 300), int(330 + (1 - u) * 80)), paper)
        tag(d, 60, 260, "SELON LE MONDE ET MEDIAPART", 30)
        if t > T["attrib"]:
            big_lines(d, ["Messages attribués", "à Jordan Bardella"], 60, 1030, 60, t, T["attrib"])
        if t > wt("17") - 0.1:
            s = back((t - wt("17") + 0.1) / 0.35)
            d.text((60, 1185), "ALORS ÂGÉ DE", font=F(40), fill=GREY)
            d.text((60, 1225), "17 ANS", font=F(int(110 * max(0.05, s))), fill=RED)
    elif t < SEG[4]:  # 4. citation mot à mot
        if t < T["quote"]:
            big_lines(d, ["On peut y lire,", "selon ces médias :"], 60, 760, 74, t, SEG[3])
        else:
            kinetic_quote(im, d, t, T["quote"], SEG[4], "MESSAGE ATTRIBUÉ · 2013",
                          "Cité par Le Monde et Mediapart · attribution contestée", 84)
    elif t < SEG[5]:  # 5. frise chronologique
        t0 = SEG[4]
        u = ease((t - t0) / 1.2)
        y = 900
        d.line([(100, y), (100 + int(880 * u), y)], fill=WHITE, width=8)
        for k, (x, date, txt, tt) in enumerate([(160, "28 SEPT.", "1re enquête Mediapart", t0 + 0.3),
                                                 (800, "26 NOV.", "Nouveaux extraits", t0 + 1.6)]):
            s = back((t - tt) / 0.35)
            if s > 0:
                r = int(26 * s)
                d.ellipse((x - r, y - r, x + r, y + r), fill=RED, outline=WHITE, width=5)
                d.text((x - 80, y - 150), date, font=F(52), fill=WHITE)
                d.text((x - 80, y + 60), txt, font=F(30), fill=GREY)
        tag(d, 60, 330, "CHRONOLOGIE", 34)
        big_lines(d, ["Des propos", "similaires", "déjà révélés"], 60, 1070, 76, t, wt("révélé") - 0.3)
    elif t < SEG[6]:  # 6. la source : bulles de conversation génériques
        t0 = SEG[5]
        tag(d, 60, 330, "LA SOURCE", 34)
        big_lines(d, ["Un ancien camarade", "de lycée"], 60, 460, 72, t, t0)
        for k, (side, w, tt) in enumerate([(0, 620, wt("reçus") - 0.2), (1, 480, wt("accepte") - 0.1),
                                            (0, 700, wt("publier")), (1, 560, wt("extraits", 2) - 0.1)]):
            s = back((t - tt) / 0.3)
            if s > 0:
                x0 = 80 if side == 0 else W - 80 - w
                y0 = 760 + k * 150
                ww, hh = int(w * s), int(110 * s)
                col = (60, 72, 96) if side == 0 else RED
                d.rounded_rectangle((x0, y0, x0 + ww, y0 + hh), radius=40, fill=col)
                if s > 0.8:
                    for j in range(3 if w > 500 else 2):
                        d.rounded_rectangle((x0 + 40, y0 + 30 + j * 0, x0 + 40 + int((ww - 100) * (0.9 - j * 0.25)), y0 + 50),
                                            radius=8, fill=(255, 255, 255, 120)) if j == 0 else None
        d.text((80, 1330), "Illustration : conversation représentée de façon schématique", font=F(22), fill=GREY)
    elif t < SEG[7]:  # 7. compteur 19
        t0 = SEG[6]
        tag(d, 60, 330, "SELON LE MONDE", 34)
        n = int(min(19, max(0, (t - wt("19") + 0.6) / 0.9 * 19)))
        f = F(400)
        txt = str(n)
        d.text(((W - d.textlength(txt, font=f)) / 2, 400), txt, font=f, fill=RED)
        big_lines(d, ["éléments", "concordants"], 60, 880, 92, t, wt("éléments") - 0.1)
        if t > wt("déclarations") - 0.2:
            for k, item in enumerate(["déclarations publiques", "messages sur X", "livres"]):
                tag(d, 60, 1110 + k * 75, item, 30, fill=NAVY2, u=ease((t - wt("déclarations") - k * 0.35) / 0.3))
    elif t < SEG[8]:  # 8. retour photo : il conteste
        im = photo_frame(t, SEG[7], SEG[8], zoom_in=False); d = ImageDraw.Draw(im); d._image = im
        tag(d, 60, 980, "SA RÉPONSE", 46, u=ease((t - SEG[7]) / 0.3))
        big_lines(d, ["Il conteste", "formellement", "en être l'auteur"], 60, 1080, 88, t, wt("conteste") - 0.1)
    elif t < SEG[9]:  # 9. sa réponse, mot à mot, puis « persécution »
        if t < T["persec"]:
            kinetic_quote(im, d, t, T["rep"] - 0.05, wt("affirme-t-il") - 0.01, "JORDAN BARDELLA · 26 NOV. 2026",
                          "Déclaration de Jordan Bardella", 70)
        else:
            tag(d, 60, 330, "JORDAN BARDELLA · 26 NOV. 2026", 34)
            d.text((50, 560), "«", font=F(170), fill=RED)
            big_lines(d, ["Une entreprise", "de persécution »"], 70, 700, 100, t, wt("entreprise") - 0.1)
    elif t < SEG[10]:  # 10. plaintes
        tag(d, 60, 330, "PROCÉDURES", 34)
        big_lines(d, ["Plaintes", "déposées pour"], 60, 520, 100, t, SEG[9])
        for k, (item, tt) in enumerate([("FAUX", wt("faux", 1)), ("USAGE DE FAUX", wt("usage")), ("DIFFAMATION", wt("diffamation"))]):
            s = back((t - tt + 0.05) / 0.3)
            if s > 0:
                tag(d, 60, 820 + k * 140, item, int(64 * min(1.15, s)), fill=WHITE, color=NAVY)
        d.text((60, 1260), "Aucune décision de justice à ce jour", font=F(34), fill=GREY)
    else:  # 11. question finale + sources (sans voix)
        t0 = SEG[10]
        big_lines(d, ["RESTE UNE", "QUESTION :"], 60, 520, 80, t, t0)
        big_lines(d, ["QUE DIRA", "LA JUSTICE ?"], 60, 760, 120, t, t0 + 0.5, color=(255, 120, 128))
        if t > t0 + 1.4:
            y = 1100
            for line in ["SOURCES", "Le Monde et Mediapart, 26 novembre 2026", "franceinfo avec AFP ; RTS, 26 novembre 2026",
                         "Messages attribués et contestés par Jordan Bardella.", "Aucune décision de justice.", CREDIT]:
                d.text((60, y), line, font=F(26 if line != "SOURCES" else 30), fill=RED if line == "SOURCES" else GREY)
                y += 44
        return im
    bug(d)
    return im


n = int(TOTAL * FPS)
TEST = os.environ.get("TEST")
for i in (range(n) if not TEST else [int(float(x) * FPS) for x in TEST.split(",")]):
    t = i / FPS
    im = render(t)
    if t < SEG[1] or SEG[7] <= t < SEG[8]:
        bug(ImageDraw.Draw(im))
    im.save(f"{OUT}/frames/{i:05d}.png")
print("frames", n, "total", round(TOTAL, 2))
