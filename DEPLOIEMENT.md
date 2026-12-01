# Mise en ligne de SentiPool pour la soutenance

Ce guide met SentiPool en ligne sur un serveur loué (VPS Linux), avec une adresse en **https**.
Le serveur est organisé pour accueillir plusieurs projets :

```
/srv/
├── proxy/                 Caddy commun : HTTPS et envoi de chaque adresse vers son projet
│   ├── docker-compose.yml
│   └── Caddyfile          un bloc par projet
└── apps/
    └── sentipool/         ce dépôt (API + interface)
```

| Conteneur | Rôle |
|---|---|
| `proxy-caddy` | Seul service exposé (ports 80 et 443) ; certificats HTTPS automatiques ; envoie `/api/...` à l'API et le reste à l'interface |
| `sentipool-api` | API FastAPI et modèles (Isolation Forest, autoencodeur) ; base SQLite dans `donnees/` |
| `sentipool-web` | Interface Next.js |

Les conteneurs communiquent par un réseau Docker commun nommé `proxy`.

Fichiers de déploiement : `docker-compose.yml` (SentiPool), `deploiement/Dockerfile.api`,
`deploiement/Dockerfile.web`, `deploiement/proxy/` (Caddy commun), `requirements-prod.txt`,
`env.exemple`, `.dockerignore`.

Dans la suite, l'adresse IP du serveur est `77.216.171.179` et l'adresse du site
`sentipool.77-216-171-179.sslip.io` (service gratuit sslip.io : l'IP écrite avec des tirets,
précédée du nom du projet). Adapter si le serveur change.

---

## Étape 1 · Publier le code sur GitHub (fait)

Le dépôt est sur https://github.com/Korosenei/sentipool. Après une modification sur le PC :

```bash
git add .
git commit -m "description du changement"
git push
```

## Étape 2 · Préparer le serveur (fait)

Connexion : `ssh root@77.216.171.179`. Docker installé, pare-feu limité à SSH, 80 et 443 :

```bash
apt update && apt -y upgrade
curl -fsSL https://get.docker.com | sh
ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
```

## Étape 3 · Organiser les dossiers et récupérer le code

Sur le serveur :

```bash
mkdir -p /srv/proxy /srv/apps
docker network create proxy
cd /srv/apps
git clone https://github.com/Korosenei/sentipool.git
cd sentipool
cp env.exemple .env
mkdir -p donnees
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
nano .env
```

Dans `.env` :

```
DOMAINE=sentipool.77-216-171-179.sslip.io
SENTIPOOL_SECRET=<la chaîne affichée par la commande python3>
```

Enregistrer avec `Ctrl+O`, `Entrée`, puis quitter avec `Ctrl+X`.

## Étape 4 · Copier la base de démonstration

Sur **le PC**, arrêter d'abord l'API locale (`Ctrl+C` dans la fenêtre d'uvicorn) : SQLite reporte
alors dans `sentipool.db` les écritures en attente. Puis, dans une seconde fenêtre Git Bash :

```bash
cd "/d/Mes_docs_personnels/_Mon master/Mon app/sentipool"
scp sentipool.db root@77.216.171.179:/srv/apps/sentipool/donnees/sentipool.db
```

De retour sur le serveur, donner la base à l'utilisateur du conteneur :

```bash
chown -R 1000:1000 /srv/apps/sentipool/donnees
ls -la /srv/apps/sentipool/donnees
```

## Étape 5 · Lancer SentiPool

```bash
cd /srv/apps/sentipool
docker compose up -d --build
```

La première construction prend 10 à 15 minutes (PyTorch, compilation de l'interface). Puis :

```bash
docker compose ps
docker compose logs --tail=30 api
```

La ligne `Modèle ... chargé` indique que l'API est prête.

## Étape 6 · Lancer le Caddy commun

```bash
cp /srv/apps/sentipool/deploiement/proxy/docker-compose.yml /srv/proxy/
cp /srv/apps/sentipool/deploiement/proxy/Caddyfile /srv/proxy/
sed -i 's/ADRESSE-IP/77-216-171-179/g' /srv/proxy/Caddyfile
cd /srv/proxy
docker compose up -d
docker compose logs --tail=20 caddy
```

Caddy obtient le certificat HTTPS en quelques secondes. Ouvrir ensuite
`https://sentipool.77-216-171-179.sslip.io`.

Vérifications rapides :
- `https://sentipool.77-216-171-179.sslip.io/api/sante` doit afficher `"modele_charge":true` ;
- `https://sentipool.77-216-171-179.sslip.io/api/docs` affiche la documentation de l'API.

## Étape 7 · Sécuriser les comptes (indispensable)

Le site est public : les comptes de test de la base locale ne doivent pas rester actifs avec leurs
mots de passe de développement.

1. Créer un compte administrateur avec un mot de passe fort :

   ```bash
   cd /srv/apps/sentipool
   docker compose exec api python -m api.initialiser --email ton.adresse@exemple.com --mot-de-passe "UnMotDePasseLongEtUnique"
   ```

   La commande crée aussi une clé d'API et l'affiche une seule fois.

2. Se connecter avec ce compte, puis dans **Accès** : créer le compte analyste de démonstration
   et **désactiver** les anciens comptes de test.

---

## Mettre à jour SentiPool après une modification

Sur le PC : `git add`, `git commit`, `git push`. Puis sur le serveur :

```bash
cd /srv/apps/sentipool
git pull
docker compose up -d --build
```

La base dans `donnees/` n'est pas touchée par une mise à jour.

## Ajouter un autre projet sur le même serveur

1. Le cloner dans `/srv/apps/<nom>` ; dans son `docker-compose.yml`, donner à ses conteneurs
   un nom unique (`container_name: <nom>-web`…), les brancher sur le réseau externe `proxy`
   et ne publier **aucun** port.
2. Ajouter un bloc à `/srv/proxy/Caddyfile` :

   ```
   <nom>.77-216-171-179.sslip.io {
   	reverse_proxy <nom>-web:3000
   }
   ```

3. Lancer le projet (`docker compose up -d --build` dans son dossier), puis recharger Caddy :

   ```bash
   cd /srv/proxy
   docker compose exec caddy caddy reload --config /etc/caddy/Caddyfile
   ```

## Le jour de la soutenance

- Ouvrir le site une fois avant de commencer, connecté, sur la vue d'ensemble.
- Garder la version locale prête à démarrer et quelques captures d'écran : si le réseau de la salle
  tombe, la démonstration continue.

## Après la soutenance

Récupérer la base si besoin, puis résilier le serveur dans l'espace client Contabo (sinon le
contrat se renouvelle) :

```bash
scp root@77.216.171.179:/srv/apps/sentipool/donnees/sentipool.db ./sentipool_serveur.db
```

## En cas de problème

| Symptôme | Piste |
|---|---|
| La page ne s'ouvre pas | `docker ps` : `proxy-caddy`, `sentipool-api` et `sentipool-web` doivent être `Up` ; `ufw status` (ports 80 et 443) |
| Pas de certificat HTTPS | `cd /srv/proxy && docker compose logs caddy` ; vérifier l'adresse dans le `Caddyfile` (tirets, pas de points dans l'IP) |
| Erreur 502 | Caddy ne joint pas le projet : vérifier que les conteneurs sont sur le réseau `proxy` (`docker network inspect proxy`) |
| « Le serveur SentiPool ne répond pas » à la connexion | `docker compose logs api` dans `/srv/apps/sentipool` ; `donnees/sentipool.db` doit exister et appartenir à 1000:1000 |
| `network proxy declared as external, but could not be found` | Créer le réseau : `docker network create proxy` |
