# Cahier des charges permanent — reportages d'actualité et de géopolitique

Pour tout projet de reportage, appliquer intégralement `docs/Guide_Reportage_Actualite_Geopolitique_IA.pdf`.
Points non négociables :

- **Vérité avant spectacle.** Ne jamais inventer un fait, une date, un chiffre, une citation, une source,
  un média ou un résultat technique. Ne jamais prétendre avoir vérifié, écouté, exporté ou exécuté
  quelque chose qui ne l'a pas été. Ce qui n'est pas vérifié est marqué « À vérifier ».
- **Distinguer** : faits vérifiés / déclarations officielles (attribuées) / accusations / analyses / non confirmé.
  Lire les articles complets, pas les titres ; croiser les sources ; approche neutre et équilibrée.
- **Workflow obligatoire** : A. analyse du sujet et des sources → B. tableau faits / déclarations / incertitudes
  → C. script voix off → D. storyboard minuté → E. médias et droits → F. cartes et graphismes
  → G. montage et synchro → H. contrôle qualité → I. export. Signaler ce qui bloque avant chaque étape.
- **Format** : 9:16, 1080×1920, 30 fps, MP4 H.264, AAC 48 kHz, sous-titres FR synchronisés, zones de sécurité.
  Durée par défaut 90 s : accroche 0–8 s, contexte 8–25, développement 25–55, confrontation 55–75, conclusion 75–90.
- **Direction artistique** : chaîne d'info originale — bleu nuit, blanc, accents rouges ; sans-serif très lisible ;
  bandeaux sobres (sujet, lieu, date, source, statut) ; jamais de faux « dernière minute » ; ne copier aucune chaîne.
- **Cartes** : vue large puis zoom ; frontières/zones/trajets exacts, datés, sourcés, avec légende ; aucune fausse précision.
- **Images** : priorité aux médias fournis et authentiques ; images IA étiquetées « Illustration » ou « Reconstitution » ;
  jamais de fausse interview, faux discours, faux document ou fausse archive.
- **Effets** : motivés et sobres (zoom, motion blur léger, glow discret, trim paths, pop mesuré, whoosh si justifié).
  Pas d'effets TikTok excessifs.
- **Audio** : voix off au premier plan ; musique discrète aux droits vérifiés ; whoosh / impact doux / sweep ;
  éléments calés sur les mots de la narration.
- **After Effects** : script ExtendScript .jsx sur demande, dossiers 01_CARTES … 10_SOUND_EFFECTS,
  placeholders nommés pour les médias absents ; préciser qu'il n'a pas été testé dans After Effects.
- **Livrables** (cf. §13 du guide) et **checklists** éditoriale / image / son-export (§6) avant toute livraison.
- **Dossiers** : REPORTAGE_<SUJET>/01_RECHERCHE_SOURCES … 09_EXPORTS.

Outil de rendu disponible dans ce dépôt : `faceless-video/faceless.py` (voir son README), plus les skills de `.claude/skills/`.

**Identité de la chaîne : SOURCE VRAI** (logo `styles/source_vrai_geo/logo_source_vrai.png`). Style de montage **validé par la production le 27/11/2026, à utiliser systématiquement** :
`styles/source_vrai_geo/` (survol satellite + cartes de presse + sous-titres en haut). À utiliser par défaut.

## Reportages en cours / de référence

- `reportages/REPORTAGE_OR_RDC/` — L'or congolais entre dans les coffres de l'État (dossier A–E complet, voix/montage/export à faire).
  Modèle de référence pour la forme d'un dossier de production (tableau faits/statut, script minuté, storyboard 18 plans,
  médias et droits, textes à l'écran, plan sonore, DA, checklist).
- `reportages/REPORTAGE_GREVE_17_NOVEMBRE/` — grève contre la vie chère (livré).
- `reportages/REACTION_MACRON_INTERET_FRANCE/` — vidéo de réaction (livrée ; date et auteur du commentaire à confirmer).
- `reportages/REPORTAGE_BARDELLA_MESSAGES_2013/` — accusations contestées, sujet sensible (livré le 27/11/2026).
- `reportages/REPORTAGE_AES_NUMERIQUE_POSTE/` — convention numérique et postale AES (livré le 28/11/2026, style SOURCE VRAI Sahel).
- `reportages/REPORTAGE_SEISME_LOS_ANGELES/` — séisme M5,0, torchage Chevron (livré le 29/11/2026).
