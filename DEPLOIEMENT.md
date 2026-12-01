# Mise en ligne de SentiPool pour la soutenance

Ce guide met SentiPool en ligne sur un serveur loué (VPS Linux), avec une adresse en **https**.
Tout tourne dans trois conteneurs Docker, décrits par `docker-compose.yml` :

| Conteneur | Rôle |
|---|---|
| `api` | API FastAPI et modèles (Isolation Forest, autoencodeur), base SQLite dans `donnees/` |
| `web` | Interface Next.js |
| `caddy` | Serveur frontal : certificat HTTPS automatique, envoie `/api/...` à l'API et le reste à l'interface |

Fichiers de déploiement : `docker-compose.yml`, `deploiement/` (Dockerfiles et Caddyfile),
`requirements-prod.txt`, `env.exemple`, `.dockerignore`.

---

## Étape 1 · Maintenant : publier le code sur GitHub

À faire une seule fois, depuis **Git Bash**, dans le dossier `sentipool`.

1. Sur https://github.com/new, créer un dépôt nommé `sentipool`, **sans** README ni .gitignore
   (le projet a déjà les siens).
2. Dans Git Bash :

   ```bash
   cd "/d/Mes_docs_personnels/_Mon master/Mon app/sentipool"
   git init
   git add .
   git status
   ```

3. **Vérifier la liste affichée par `git status`** avant d'aller plus loin. Elle ne doit contenir
   ni `.venv/`, ni `wheels/`, ni `data/raw/`, ni `sentipool.db`, ni `frontend/node_modules/`.
   Les fichiers `artefacts/*` et `data/processed/rapport_evaluation.json` doivent y figurer.

4. Envoyer :

   ```bash
   git commit -m "SentiPool : code, modèles et fichiers de déploiement"
   git branch -M main
   git remote add origin https://github.com/Korosenei/sentipool.git
   git push -u origin main
   ```

   Git ouvre le navigateur pour la connexion à GitHub la première fois.

> Ce qui part sur GitHub : le code, les artefacts du modèle (3 Mo) et le rapport d'évaluation.
> Ce qui n'y va jamais : la base `sentipool.db` (comptes, mots de passe hachés, décisions),
> le fichier `.env` (clé secrète) et le jeu de données PaySim.

---

## Étape 2 · Le jour de la location : préparer le serveur

Offre conseillée : Contabo Cloud VPS, **durée 1 mois**, région **Union européenne**,
système **Ubuntu 24.04**, sans option payante. Il faut au moins **4 Go de RAM**.

Après la commande, Contabo envoie par e-mail l'**adresse IP** du serveur et le mot de passe `root`.
Dans la suite, remplacer `203.0.113.45` par cette adresse.

1. Se connecter depuis Git Bash :

   ```bash
   ssh root@203.0.113.45
   ```

2. Sur le serveur, installer Docker et ouvrir uniquement les ports nécessaires :

   ```bash
   apt update && apt -y upgrade
   curl -fsSL https://get.docker.com | sh
   ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
   ```

3. Récupérer le code et créer le fichier de réglages :

   ```bash
   git clone https://github.com/Korosenei/sentipool.git
   cd sentipool
   cp env.exemple .env
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"
   nano .env
   ```

   Dans `.env`, renseigner :
   - `DOMAINE=203.0.113.45.sslip.io` (l'adresse IP suivie de `.sslip.io` : une adresse gratuite
     qui pointe vers le serveur et permet le certificat HTTPS ; un nom de domaine acheté fonctionne
     aussi, après l'avoir fait pointer vers l'IP) ;
   - `SENTIPOOL_SECRET=` la valeur affichée par la commande `python3 -c ...`.

   Enregistrer avec `Ctrl+O`, `Entrée`, puis quitter avec `Ctrl+X`.

4. Préparer le dossier de la base :

   ```bash
   mkdir -p donnees
   ```

## Étape 3 · Copier la base de démonstration

Sur **ton PC**, arrêter d'abord l'API locale (`Ctrl+C` dans la fenêtre d'uvicorn) : SQLite reporte
alors dans `sentipool.db` les écritures en attente dans `sentipool.db-wal`.
Puis, dans Git Bash sur le PC :

```bash
cd "/d/Mes_docs_personnels/_Mon master/Mon app/sentipool"
scp sentipool.db root@203.0.113.45:/root/sentipool/donnees/sentipool.db
```

De retour sur le serveur, donner la base à l'utilisateur du conteneur :

```bash
chown -R 1000:1000 /root/sentipool/donnees
```

## Étape 4 · Lancer

Sur le serveur, dans `/root/sentipool` :

```bash
docker compose up -d --build
```

La première construction prend 10 à 15 minutes (installation de PyTorch et compilation de
l'interface). Suivre le démarrage :

```bash
docker compose ps
docker compose logs -f api
```

La ligne `Modèle ... chargé` indique que l'API est prête (`Ctrl+C` pour quitter les journaux).
Ouvrir ensuite `https://203.0.113.45.sslip.io` dans le navigateur.

Vérifications rapides :
- `https://203.0.113.45.sslip.io/api/sante` doit afficher `"modele_charge":true` ;
- `https://203.0.113.45.sslip.io/api/docs` affiche la documentation interactive de l'API.

## Étape 5 · Sécuriser les comptes (indispensable)

Le site est public : les comptes de test de la base locale ne doivent pas rester actifs avec leurs
mots de passe de développement.

1. Créer un compte administrateur avec un mot de passe fort :

   ```bash
   docker compose exec api python -m api.initialiser --email ton.adresse@exemple.com --mot-de-passe "UnMotDePasseLongEtUnique"
   ```

   La commande crée aussi une clé d'API et l'affiche une seule fois : la noter si besoin.

2. Se connecter avec ce compte, puis dans **Accès** : créer le compte analyste de démonstration
   et **désactiver** les anciens comptes de test.

---

## Mettre à jour après une modification

Sur le PC : `git add`, `git commit`, `git push`. Puis sur le serveur :

```bash
cd /root/sentipool
git pull
docker compose up -d --build
```

La base dans `donnees/` n'est pas touchée par une mise à jour.

## Le jour de la soutenance

- Ouvrir le site une fois avant de commencer, connecté, sur la vue d'ensemble.
- Garder la version locale prête à démarrer et quelques captures d'écran : si le réseau de la salle
  tombe, la démonstration continue.

## Après la soutenance

Dans l'espace client Contabo, **résilier** le serveur (sinon le contrat se renouvelle), après avoir
récupéré la base si besoin :

```bash
scp root@203.0.113.45:/root/sentipool/donnees/sentipool.db ./sentipool_serveur.db
```

## En cas de problème

| Symptôme | Piste |
|---|---|
| La page ne s'ouvre pas | `docker compose ps` : les trois conteneurs doivent être `running` ; vérifier `ufw status` (ports 80 et 443) |
| Pas de certificat HTTPS | `docker compose logs caddy` ; vérifier `DOMAINE` dans `.env` (adresse IP exacte suivie de `.sslip.io`) |
| « Le serveur SentiPool ne répond pas » à la connexion | `docker compose logs api` ; vérifier que `donnees/sentipool.db` existe et appartient à 1000:1000 |
| Mémoire insuffisante pendant la construction | Le serveur doit avoir au moins 4 Go de RAM |
