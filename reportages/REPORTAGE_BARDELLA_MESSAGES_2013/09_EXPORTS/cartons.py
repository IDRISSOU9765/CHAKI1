"""Cartons d'information (1020x1000) et photos créditées pour le sujet Bardella."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

OUT, FONT, OVDIR = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
NAVY, NAVY2, RED, WHITE, GREY = (8, 20, 43), (16, 36, 70), (230, 57, 70), (255, 255, 255), (185, 197, 215)
CW, CH = 1020, 1000


def f(s):
    return ImageFont.truetype(FONT, s)


def wrap(d, text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    return lines + ([cur] if cur else [])


def card(name, label, big, small="", big_size=74, big_color=WHITE, quote=False):
    im = Image.new("RGB", (CW, CH), NAVY)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, CW - 1, CH - 1), outline=NAVY2, width=6)
    fl = f(34)
    d.rectangle((50, 60, 50 + d.textlength(label, font=fl) + 44, 124), fill=RED)
    d.text((72, 72), label, font=fl, fill=WHITE)
    fb = f(big_size)
    lines = wrap(d, big, fb, CW - 140)
    lh = int(big_size * 1.2)
    y = (CH - len(lines) * lh) // 2 - (40 if small else 0)
    if quote:
        d.text((50, y - 165), "«", font=f(160), fill=RED)
    for line in lines:
        d.text((70, y), line, font=fb, fill=big_color)
        y += lh
    if small:
        y += 30
        for line in wrap(d, small, f(32), CW - 140):
            d.text((70, y), line, font=f(32), fill=GREY)
            y += 44
    im.save(os.path.join(OUT, name + ".png"))


card("c_date", "RÉVÉLATIONS", "26 NOVEMBRE 2026", "Le Monde et Mediapart publient de nouveaux extraits", 90)
card("c_huissier", "SELON LE MONDE ET MEDIAPART", "Conversation Facebook Messenger · 2013",
     "Certifiée par un huissier", 72)
card("c_quote", "MESSAGE ATTRIBUÉ · 2013", "Ce sont les sionistes qui sont à la tête des banques »",
     "Cité par Le Monde et Mediapart · attribution contestée par Jordan Bardella", 66, quote=True)
card("c_sept", "CHRONOLOGIE", "28 SEPTEMBRE 2026", "Première enquête de Mediapart", 90)
card("c_source", "LA SOURCE", "Un ancien camarade de lycée",
     "accepte la publication de nouveaux extraits (Mediapart)", 78)
card("c_19", "SELON LE MONDE", "19 éléments concordants",
     "entre ces messages et ses déclarations publiques, ses tweets et ses livres", 84, big_color=(255, 120, 128))
card("c_reponse", "RÉPONSE DE JORDAN BARDELLA",
     "Ces propos ne correspondent ni à mes idées, ni à mes valeurs, ni à mes convictions »",
     "Jordan Bardella, 26 novembre 2026", 62, quote=True)
card("c_persec", "RÉPONSE DE JORDAN BARDELLA", "Une entreprise de persécution »",
     "Jordan Bardella, 26 novembre 2026", 80, quote=True)
card("c_plaintes", "PROCÉDURES", "Plaintes pour faux, usage de faux et diffamation",
     "Déposées par Jordan Bardella · aucune décision de justice à ce jour", 70)

# photos : recadrage carré sur le haut (visage) + crédit incrusté (obligation des licences CC BY / BY-SA)
PHOTOS = {"p_portrait": "jordan-bardella-cropped_aa35fd9d.jpg",
          "p_strasbourg": "jordan-bardella---strasbourg-european-pa_7cbf470f.jpg"}
for name, fn in PHOTOS.items():
    meta = json.load(open(os.path.join(OVDIR, fn + ".json")))
    im = Image.open(os.path.join(OVDIR, fn)).convert("RGB")
    s = min(im.width, im.height)
    top = int((im.height - s) * 0.15)
    im = im.crop(((im.width - s) // 2, top, (im.width - s) // 2 + s, top + s)).resize((CW, CW), Image.LANCZOS)
    d = ImageDraw.Draw(im, "RGBA")
    lic = {"by": "CC BY", "by-sa": "CC BY-SA", "cc0": "CC0"}.get(meta["license"], meta["license"].upper())
    credit = f"Photo : {meta['creator']} · {lic} {meta.get('license_version') or ''} · Wikimedia Commons"
    tw = d.textlength(credit, font=f(24))
    d.rectangle((CW - tw - 40, CW - 50, CW, CW), fill=(0, 0, 0, 150))
    d.text((CW - tw - 20, CW - 42), credit, font=f(24), fill=WHITE)
    im.save(os.path.join(OUT, name + ".png"))
print("ok")
