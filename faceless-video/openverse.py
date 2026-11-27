#!/usr/bin/env python3
"""
Recherche et téléchargement d'images sous licence libre via Openverse (api.openverse.org),
avec la mention de crédit obligatoire pour chaque image.

    python3 openverse.py "manifestation Paris" --n 8 --out medias/        # cherche + télécharge
    python3 openverse.py "Assemblée nationale" --list                     # liste seulement

Par défaut : licences autorisant l'usage commercial ET la modification (recadrage, montage),
ce qui convient à une vidéo publiée sur TikTok / Reels / Shorts.
Chaque téléchargement ajoute une ligne à CREDITS.md et un fichier .json (auteur, licence, source).
Vérifier toujours la page source : Openverse indexe des œuvres tierces et ne garantit pas les droits.
"""
import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.error
import urllib.request

API = "https://api.openverse.org/v1/images/"
UA = "faceless-video-openverse/1.0 (outil de reportage; images sous licence libre)"
LICENSE_NAMES = {"by": "CC BY", "by-sa": "CC BY-SA", "by-nd": "CC BY-ND", "by-nc": "CC BY-NC",
                 "by-nc-sa": "CC BY-NC-SA", "by-nc-nd": "CC BY-NC-ND", "cc0": "CC0", "pdm": "Domaine public"}


def get(url, binary=False, tries=5):
    import time
    for k in range(tries):
        try:
            headers = {"User-Agent": UA}
            if os.environ.get("OPENVERSE_TOKEN") and url.startswith(API):
                headers["Authorization"] = "Bearer " + os.environ["OPENVERSE_TOKEN"]
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=40) as r:
                data = r.read()
            return data if binary else json.loads(data)
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == tries - 1:  # 429 = trop de requêtes : on patiente puis on réessaie
                raise
            wait = int(e.headers.get("Retry-After") or 0) or 5 * 2 ** k
            if not url.startswith(API):  # hébergeur de l'image (Wikimedia, Flickr) : courte pause puis nouvel essai
                wait = min(wait, 10 * (k + 1))
            elif wait > 120:  # quota anonyme Openverse épuisé pour longtemps : inutile d'attendre
                raise RuntimeError(f"quota anonyme Openverse épuisé (réessayer dans {wait // 3600} h {wait % 3600 // 60} min, "
                                   "ou utiliser une clé : variable OPENVERSE_TOKEN)") from e
            print(f"    limite de requêtes ({urllib.parse.urlparse(url).netloc}), nouvel essai dans {wait} s…")
            time.sleep(wait)


def search(q, n, license_type, orientation, source):
    params = {"q": q, "page_size": max(1, min(n, 20)), "license_type": license_type, "mature": "false"}
    if orientation:
        params["aspect_ratio"] = {"vertical": "tall", "horizontal": "wide", "square": "square"}[orientation]
    if source:
        params["source"] = source
    return get(API + "?" + urllib.parse.urlencode(params)).get("results", [])


def credit(r):
    lic = LICENSE_NAMES.get(r.get("license"), (r.get("license") or "").upper())
    ver = r.get("license_version") or ""
    who = r.get("creator") or "auteur inconnu"
    return f"« {r.get('title') or 'Sans titre'} » — {who} — {lic} {ver}".strip() + f" — {r.get('foreign_landing_url')}"


def slug(s):
    s = re.sub(r"[^\w-]+", "-", (s or "image").lower()).strip("-")
    return s[:40] or "image"


def main():
    p = argparse.ArgumentParser(description="Images sous licence libre via Openverse, avec crédits.")
    p.add_argument("query")
    p.add_argument("--n", type=int, default=6, help="Nombre d'images (max 20).")
    p.add_argument("--out", default="openverse_medias")
    p.add_argument("--list", action="store_true", help="Lister sans télécharger.")
    p.add_argument("--license", default="commercial,modification",
                   help="Filtre Openverse license_type (défaut : commercial,modification).")
    p.add_argument("--orientation", choices=["vertical", "horizontal", "square"])
    p.add_argument("--source", help="Ex. wikimedia, flickr (séparés par des virgules).")
    a = p.parse_args()

    try:
        results = search(a.query, a.n, a.license, a.orientation, a.source)
    except Exception as e:
        sys.exit(f"Openverse inaccessible : {e}")
    if not results:
        sys.exit("Aucun résultat.")
    os.makedirs(a.out, exist_ok=True)
    credits_path = os.path.join(a.out, "CREDITS.md")
    for i, r in enumerate(results, 1):
        print(f"{i:2d}. {r.get('width')}x{r.get('height')}  {credit(r)}")
        if a.list:
            continue
        url = r.get("url")
        ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower() or ".jpg"
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            ext = ".jpg"
        name = f"{slug(r.get('title'))}_{r['id'][:8]}{ext}"
        path = os.path.join(a.out, name)
        try:
            data = get(url, binary=True)
        except Exception as e:  # hôte de l'image non autorisé, lien mort…
            print(f"    téléchargement impossible ({e}) — page : {r.get('foreign_landing_url')}")
            continue
        with open(path, "wb") as f:
            f.write(data)
        meta = {k: r.get(k) for k in ("id", "title", "creator", "creator_url", "license", "license_version",
                                       "license_url", "attribution", "foreign_landing_url", "url", "source",
                                       "width", "height")}
        with open(path + ".json", "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)
        with open(credits_path, "a", encoding="utf-8") as f:
            f.write(f"- `{name}` : {credit(r)}\n")
        print(f"    -> {path}")
    if not a.list:
        print(f"\nCrédits à afficher ou à mettre en description : {credits_path}")


if __name__ == "__main__":
    main()
