"""Carte animée 1080x1920 : France (Natural Earth 1:50m via world-atlas), zoom vers l'ouest,
puis épingles qui apparaissent aux instants où la voix cite chaque lieu."""
import json, math, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

TOPO, FONT, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
W, H, FPS, SS = 1080, 1920, 30, 2
DUR = float(sys.argv[4]) if len(sys.argv) > 4 else 9.0
NAVY, NAVY2, LAND, RED, WHITE = (8, 20, 43), (14, 34, 66), (24, 52, 98), (230, 57, 70), (255, 255, 255)

# lieux : (nom affiché, lat, lon, instant d'apparition en s depuis le début du plan)
PLACES = [("Saint-Nazaire", 47.2806, -2.2086, 2.45), ("Niort", 46.3237, -0.4588, 3.55),
          ("Thouars", 46.9761, -0.2153, 4.35), ("Orne · 5 manifestations", 48.4329, 0.0913, 5.55)]

topo = json.load(open(TOPO))
sx, sy = topo["transform"]["scale"]
tx, ty = topo["transform"]["translate"]
arcs = []
for arc in topo["arcs"]:
    x = y = 0
    pts = []
    for dx, dy in arc:
        x += dx; y += dy
        pts.append((x * sx + tx, y * sy + ty))
    arcs.append(pts)


def ring(idx):
    pts = []
    for i in idx:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(a if not pts else a[1:])
    return pts


def polys(geom):
    if geom["type"] == "Polygon":
        return [[ring(r) for r in geom["arcs"]]]
    if geom["type"] == "MultiPolygon":
        return [[ring(r) for r in p] for p in geom["arcs"]]
    return []


countries = [(g.get("id"), polys(g)) for g in topo["objects"]["countries"]["geometries"]]
LAT0 = 46.6
K = math.cos(math.radians(LAT0))


def ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def camera(t):
    # plan large France -> zoom sur l'ouest (de Saint-Nazaire à l'Orne)
    u = ease((t - 0.4) / 2.0)
    c0, c1 = (2.3, 46.6), (-0.95, 47.3)
    s0, s1 = 1000 / (12.5 * K), 1000 / (6.2 * K)  # pixels par degré de longitude
    cx = c0[0] + (c1[0] - c0[0]) * u
    cy = c0[1] + (c1[1] - c0[1]) * u
    s = s0 * (s1 / s0) ** u
    return cx, cy, s


def proj(lon, lat, cam):
    cx, cy, s = cam
    return ((W / 2 + (lon - cx) * K * s) * SS, (H * 0.47 - (lat - cy) * s) * SS)


f_lab = ImageFont.truetype(FONT, 46 * SS)
f_title = ImageFont.truetype(FONT, 54 * SS)
f_small = ImageFont.truetype(FONT, 28 * SS)
os.makedirs(OUT, exist_ok=True)
n = int(DUR * FPS)
for i in range(n):
    t = i / FPS
    cam = camera(t)
    im = Image.new("RGB", (W * SS, H * SS), NAVY)
    d = ImageDraw.Draw(im)
    for cid, ps in countries:
        fill = LAND if cid == "250" else NAVY2
        for p in ps:
            outer = [proj(x, y, cam) for x, y in p[0]]
            xs = [q[0] for q in outer]; ys = [q[1] for q in outer]
            if max(xs) < 0 or min(xs) > W * SS or max(ys) < 0 or min(ys) > H * SS:
                continue
            d.polygon(outer, fill=fill)
            for hole in p[1:]:
                d.polygon([proj(x, y, cam) for x, y in hole], fill=NAVY)
            d.line(outer + [outer[0]], fill=(255, 255, 255) if cid == "250" else (60, 85, 125),
                   width=(3 if cid == "250" else 2) * SS)
    for name, lat, lon, t0 in PLACES:
        if t < t0:
            continue
        k = min(1.0, (t - t0) / 0.18) * (1 + 0.25 * math.sin(math.pi * min(1.0, (t - t0) / 0.35)))
        x, y = proj(lon, lat, cam)
        r = 16 * SS * k
        ring_r = r + (t - t0) * 40 * SS
        a = max(0, 1 - (t - t0) / 1.2)
        if a > 0:
            d.ellipse((x - ring_r, y - ring_r, x + ring_r, y + ring_r), outline=RED, width=int(3 * SS))
        d.ellipse((x - r, y - r, x + r, y + r), fill=RED, outline=WHITE, width=int(4 * SS))
        if k > 0.6:
            tw = d.textlength(name, font=f_lab)
            lx = x + 30 * SS
            if lx + tw + 40 * SS > W * SS:  # pas la place à droite : étiquette à gauche du point
                lx = x - 30 * SS - tw
            ly = y - 30 * SS
            d.rectangle((lx - 16 * SS, ly - 8 * SS, lx + tw + 16 * SS, ly + 62 * SS), fill=WHITE)
            d.rectangle((lx - 16 * SS, ly - 8 * SS, lx - 8 * SS, ly + 62 * SS), fill=RED)
            d.text((lx, ly), name, font=f_lab, fill=NAVY)
    # titre et légende de source
    d.rectangle((60 * SS, 250 * SS, 60 * SS + d.textlength("MOBILISATIONS ANNONCÉES", font=f_title) + 40 * SS, 340 * SS), fill=RED)
    d.text((80 * SS, 262 * SS), "MOBILISATIONS ANNONCÉES", font=f_title, fill=WHITE)
    d.text((80 * SS, 360 * SS), "Mardi 17 novembre 2026 · lieux cités par la presse régionale",
           font=f_small, fill=(210, 220, 235))
    d.text((80 * SS, 1440 * SS), "Fond de carte : Natural Earth (domaine public)", font=f_small, fill=(150, 170, 200))
    im.resize((W, H), Image.LANCZOS).save(f"{OUT}/{i:04d}.png")
print("frames", n)
