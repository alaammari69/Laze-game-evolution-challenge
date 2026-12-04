# Laser Maze Evolution — Nuit de l'Info 2026 (défi Lasergame Evolution)

Labyrinthe néon en 2.5D : traversez des portes aux effets cachés qui changent avec le temps, tirez sur les murs pour créer des raccourcis, évitez (ou abattez) les ennemis, et trouvez la sortie avant la fin du chrono.

## Liens
- **Jeu (page à ouvrir)** : <<À REMPLIR : URL Render, ex. https://laser-maze-evolution.onrender.com>>
- **Code (Git)** : <<À REMPLIR : lien GitHub/GitLab>>
- Version 2D alternative : `<URL>/index.html`

> L'hébergement gratuit s'endort après inactivité : la première ouverture peut prendre ~1 minute. Merci de patienter.

## Comment jouer (procédure)
1. Ouvrir le lien, saisir un **pseudo**, choisir une **difficulté** (Facile / Moyen / Difficile / Perso) puis cliquer **START**.
2. **Déplacement** : flèches ou ZQSD/WASD (touches W A S D). **Tir** : ESPACE (dans la direction regardée).
3. Atteindre la case verte **E** (la sortie) avant la fin du temps. Le score final = points + 5 × secondes restantes.
4. Options : **Glow** (effet néon, à désactiver si le jeu rame), **Follow cam** (caméra qui suit le joueur, utile sur les grands labyrinthes).
5. Le **classement mondial (Top 10)** est affiché à droite ; seules les victoires sont enregistrées.

## Actions et séquences cachées (résumé)
Toutes les portes (cyan translucide) se ressemblent. Chaque porte a un effet tiré au hasard, **re-tiré toutes les 10 secondes** pour les portes pas encore ouvertes ("DOORS SHIFTED!").

| Effet | Résultat |
|---|---|
| +100 points (2 chances sur 9, le plus fréquent) | +100 |
| −50 points | −50 |
| Commandes inversées | 6 s (le joueur devient jaune) |
| Points inversés | 8 s : les bonus/malus de portes ouvertes pendant ce temps sont inversés |
| Téléportation | case libre aléatoire |
| +6 s / −6 s | modifie le chrono |
| Tir rapide | 10 s de cadence rapide |

- **Séquence secrète** : ouvrir **3 portes « +100 » d'affilée** → bonus **+300** et **15 s de tir rapide** (message "SECRET: TRIPLE BONUS").
- **Murs destructibles** (contour magenta) : un tir les détruit pour créer un raccourci. Environ 30 % sont des **pièges** (identiques à l'œil) : −5 s quand on les détruit.
- **Ennemis** : *chasseurs* (triangles rouges) qui poursuivent le joueur par le plus court chemin quand il est à moins de 9 cases de chemin, et *patrouilleurs* (losanges violets) qui parcourent le labyrinthe. Contact : −75 points (1,5 s d'invulnérabilité). Un tir les abat : +50 points (ils réapparaissent après 8 s).
- Le temps limite dépend de la taille du labyrinthe (90 s en 21×13).

| Difficulté | Taille | Ennemis |
|---|---|---|
| Facile | 17×11 | 2 |
| Moyen | 21×13 | 3 |
| Difficile | 31×19 | 8 |
| Perso | 9–61 (impair) | 0–30 |

## Technique
- **Backend** : Python / FastAPI. Toute la logique de jeu (labyrinthe généré aléatoirement, règles, ennemis par parcours de graphe BFS, score) est dans `game.py`, exécutée côté serveur ; le client envoie seulement les touches et affiche l'état (WebSocket). Le score est calculé par le serveur, pas par le navigateur.
- **Classement** : SQLite (`scores.db`), API `GET /api/scores`.
- **Front** : three.js (rendu 2.5D, effet bloom) dans `static/index3d.html` ; version Canvas 2D dans `static/index.html`.
- **Lancer en local** : `pip install -r requirements.txt` puis `python main.py` → http://127.0.0.1:8000

## Non réalisé
Multijoueur, vue visiteur, ennemis qui tirent, modes de jeu supplémentaires, commandes tactiles.

## Crédits
- three.js (licence MIT) chargé via CDN.
- Musique : <<À REMPLIR : titre, auteur, licence libre de droits, lien>>.
- Effets sonores : générés dans le navigateur (Web Audio API), aucun fichier externe.
- Équipe : <<À REMPLIR>>.
- Code écrit avec l'aide d'un assistant IA (Claude, Anthropic).
