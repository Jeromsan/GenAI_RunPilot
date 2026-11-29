# Vidéo de démonstration RunPilot - guide pour l'enregistrement

À rendre avec le projet avant le **30 novembre, 23h59**. Durée : **3 à 5 minutes**.
L'énoncé demande de montrer quatre choses : un cas réussi, une abstention, une tâche en plusieurs étapes avec sa trace, et une action validée par l'utilisateur.

**À enregistrer avant le 3 décembre**, sinon les questions météo ne marchent plus (Open-Meteo ne prévoit que les 16 prochains jours).

---

## Étape 1 - Récupérer la dernière version du code

Merwane a modifié le projet : le niveau 3 a été refait, le niveau 2 a un nouvel outil et l'interface affiche plus de choses. **Il faut cette version pour la vidéo**, pas l'ancienne `feature/week4`.

- Si Merwane l'a déjà poussée sur GitHub, faites un `git pull` de la branche qu'il vous indique.
- Sinon, demandez-lui de la pousser d'abord, ou enregistrez la vidéo sur son Mac, où tout est déjà installé.

## Étape 2 - Installer et lancer l'interface

**Windows (PowerShell), dans le dossier du projet :**
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

**Mac :**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```

Ouvrez le fichier `.env` et mettez la clé API du groupe après `OPENAI_API_KEY=`. Ensuite :
```
python -m runpilot.rag.build
streamlit run app.py
```
L'interface s'ouvre dans le navigateur. En haut, la liste « Niveau » permet de choisir entre 0, 1, 2 et 3.

## Étape 3 - Préparer l'enregistrement

- Outil d'enregistrement : sur Windows, Xbox Game Bar (Win + G) ou OBS ; sur Mac, Cmd + Shift + 5.
- Agrandissez la fenêtre du navigateur et zoomez un peu (Ctrl ou Cmd et +) pour que le texte soit lisible.
- Gardez ce document ouvert à côté pour copier-coller les questions, plutôt que de les taper en direct.
- Ouvrez aussi le fichier `evaluation/results/final-20261129T192142Z-table.md`, qui contient le tableau des résultats (scène 5).
- Faites un essai rapide de chaque question avant d'enregistrer. Les réponses changent un peu d'une fois à l'autre, c'est normal.

---

## Étape 4 - Les scènes

### Scène 0 - Introduction (20 s)
**Montrer** l'interface.
**Dire** : « RunPilot est un coach de course à pied construit en quatre niveaux : un LLM seul, un RAG qui cite ses sources, un agent avec des outils, et un planificateur. Chaque niveau est mesuré sur les mêmes 40 cas de test. »

### Scène 1 - Un cas réussi : pourquoi le RAG aide (45 s)
**Question à coller :**
```
Combien de temps doit durer l'exemple d'echauffement du NHS ?
```
1. Choisir **niveau 0**, cliquer sur Envoyer. Pendant notre évaluation, il a répondu « 5 minutes », ce qui est faux (le guide dit au moins six). S'il répond juste cette fois, montrez simplement qu'il ne cite aucune source.
2. Choisir **niveau 1**, renvoyer la même question. Il répond « au moins six minutes » et affiche la source [S1] avec son lien.

**Dire** : « Le LLM seul donne un chiffre plausible mais invérifiable. Le RAG retrouve le guide du NHS et cite sa source. »

### Scène 2 - Une abstention (30 s)
**Niveau 1.** Question :
```
Quel est mon VO2 max actuel ?
```
Il répond qu'il ne trouve pas l'information dans les documents.
Ouvrir **« Détails de l'exécution »** : les similarités des extraits sont toutes sous 0,40, donc RunPilot n'appelle même pas le modèle (0 token).

**Dire** : « L'information n'est pas dans nos documents, donc il s'abstient au lieu d'inventer. »

### Scène 3 - Une tâche en plusieurs étapes, avec sa trace (75 s)
**Niveau 3.** Question :
```
Je vise 5 km en 27 minutes, cours les mardis et samedis, et serai a Montreal (45.5019, -73.5674) le 2026-12-05. Calcule mon allure, consulte la meteo et prepare un calendrier a confirmer.
```
1. Montrer la réponse : l'allure (5:24 min/km), la météo et l'aperçu des séances.
2. Montrer le tableau **« Plan (niveau 3) »** : les étapes E1, E2… et de quelles étapes elles dépendent.
3. Ouvrir **« Détails de l'exécution »** et faire défiler : `planner` (le modèle écrit le plan), `plan_validation` (Python vérifie le plan), les outils avec leur numéro de vague (allure et météo partent ensemble à la vague 1), puis `solver` (le modèle rédige la réponse). En haut : le nombre d'appels au modèle, les tokens et la durée.

**Dire** : « Le modèle planifie une seule fois. Python vérifie le plan et lance les outils, en parallèle quand c'est possible. Un second appel rédige la réponse. Toutes ces étapes sont enregistrées dans un journal JSONL. »

En option, si vous avez le temps : renvoyez la même question au **niveau 2** et montrez qu'il fait en général plus d'appels au modèle.

### Scène 4 - Une action validée par l'utilisateur (45 s)
Garder le résultat de la scène 3, ou utiliser le **niveau 2** avec :
```
Je cours 5 km en 30 minutes et peux courir trois fois par semaine. Propose une semaine prudente de preparation 5 km, calcule mon allure moyenne et prepare les seances pour mon calendrier sans creer de fichier avant ma confirmation.
```
1. Montrer **« Aperçu des séances »** et le message d'avertissement : à ce moment, aucun fichier n'existe.
2. Cliquer sur **« Confirmer et préparer le fichier .ics »**.
3. Cliquer sur **« Télécharger le calendrier .ics »** et, si possible, l'ouvrir pour montrer les séances dans un calendrier.

**Dire** : « Ajouter des séances au calendrier est la seule action qui écrit quelque chose. Elle attend toujours la confirmation de l'utilisateur, et c'est vérifié dans le code, pas seulement dans le prompt. »

### Scène 5 - Résultats et un échec analysé (30 s)
**Montrer** le tableau des résultats (`final-20261129T192142Z-table.md`).
**Dire**, en résumé :
- « Le RAG rend les réponses vérifiables. L'agent accomplit les tâches, 10 sur 10, ce que les niveaux 0 et 1 ne savent pas faire, mais il consomme trois fois plus de tokens que le RAG. »
- « Le planificateur fait 26 % d'appels en moins que l'agent sur les tâches, mais il n'est pas plus rapide. »
- « Un échec analysé : dans notre première version, le planificateur oubliait le calendrier dans 6 tâches sur 10. Une règle dans le code a corrigé ça, on est passés de 4 sur 10 à 10 sur 10. »

### Fin (10 s)
**Dire** : « Tout le tableau se reproduit avec la commande `python eval.py`. Merci. »

---

## Étape 5 - Après l'enregistrement

- Vérifiez que la vidéo dure entre 3 et 5 minutes, et que le son et le texte sont lisibles.
- Ne montrez jamais le fichier `.env` à l'écran : il contient la clé API.
- Exportez en MP4, puis envoyez la vidéo à Merwane, ou mettez-la en ligne (YouTube en non répertorié, ou Google Drive) et ajoutez le lien dans le README avant la remise.
