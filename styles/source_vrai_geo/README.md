# Style SOURCE VRAI — survol satellite + cartes de presse

Inspiré de la vidéo de référence « 24 hours in geopolitics » (sans en reprendre le nom ni le logo).

- Fond : imagerie satellite NASA Blue Marble (GIBS, domaine public), assombrie, survol continu sans coupe.
- Frontières Natural Earth ; pays concerné rempli de son drapeau en transparence ; repères drapeau + étiquette
  mono noire ; épingle de ville.
- Cartes de presse centrales : bandeau noir (point rouge, MÉDIA en majuscules, date mono), corps serif,
  passage clé surligné en rouge, pied de carte mono indiquant la source réelle (jamais présentée comme capture).
- Sous-titres en haut (y ≈ 11,5 %), 2 à 4 mots, mot-clé rouge #E63946.
- Vignette rouge sur les moments forts ; titre d'ouverture blanc/rouge ; carton final avec le logo SOURCE VRAI.
- Rendu : `sv_geo.py` (Pillow, image par image), 4 processus en parallèle ; sous-titres ASS ; sons earshot.

Image satellite : `https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0&LAYERS=BlueMarble_ShadedRelief_Bathymetry&STYLES=&CRS=EPSG:4326&BBOX=34,-12,60,22&WIDTH=6800&HEIGHT=5200&FORMAT=image/jpeg`
(adapter la BBOX au sujet).

## Ajouts validés (27/11/2026)
- **Bandeau INFO défilant** en bas (y = 1408 px, au-dessus de la zone d'interface TikTok) : étiquette rouge « INFO »
  fixe + titres factuels et sourcés qui défilent (150 px/s). Jamais « DERNIÈRE MINUTE » sans urgence réelle.
- **Petites étiquettes rouges** (mono, majuscules) en haut de chaque carte : type d'information · statut
  (RÉVÉLATION, DOCUMENT, MESSAGE ATTRIBUÉ · CONTESTÉ, DÉCLARATION OFFICIELLE, DÉMENTI, ANALYSE DE PRESSE,
  TÉMOIGNAGE, CHRONOLOGIE, PROCÉDURE JUDICIAIRE · EN COURS…).
