# SentiPool : guide des commandes

Toutes les commandes utiles, du PC au serveur, rangées par situation.
Repères :

| Élément | Valeur |
|---|---|
| Site en ligne | https://sentipool.77-216-171-179.sslip.io |
| Documentation de l'API | https://sentipool.77-216-171-179.sslip.io/api/docs (et `/api/redoc`) |
| Serveur (Contabo) | `77.216.171.179`, utilisateur `root` |
| Projet sur le serveur | `/srv/apps/sentipool` |
| Caddy commun (HTTPS) | `/srv/proxy` |
| Projet sur le PC | `D:\Mes_docs_personnels\_Mon master\Mon app\sentipool` |
| Dépôt GitHub | https://github.com/Korosenei/sentipool |

> Les mots de passe, clés d'API et la clé secrète (`SENTIPOOL_SECRET`) ne figurent jamais dans ce
> guide ni sur GitHub. Les remplacer dans les commandes par les vôtres (`<…>`).

---

## 1. Se connecter au serveur

Depuis **Git Bash** sur le PC :

```bash
ssh root@77.216.171.179
```

Pour quitter le serveur : `exit`.

---

## 2. Vérifier que tout tourne (serveur)

```bash
docker ps                                   # proxy-caddy, sentipool-api, sentipool-web doivent être "Up"
curl -s https://sentipool.77-216-171-179.sslip.io/api/sante   # doit contenir "modele_charge":true
```

Journaux (les 30 dernières lignes ; ajouter `-f` pour suivre en direct, `Ctrl+C` pour sortir) :

```bash
cd /srv/apps/sentipool
docker compose logs --tail=30 api
docker compose logs --tail=30 web
cd /srv/proxy
docker compose logs --tail=30 caddy
```

---

## 3. Démarrer, arrêter, redémarrer (serveur)

SentiPool :

```bash
cd /srv/apps/sentipool
docker compose up -d          # démarrer
docker compose stop           # arrêter (sans rien supprimer)
docker compose restart api    # redémarrer l'API seule (ou : web)
docker compose down           # arrêter et retirer les conteneurs (la base est conservée)
```

Caddy commun :

```bash
cd /srv/proxy
docker compose up -d
docker compose restart
```

Après un redémarrage du serveur, tout repart seul (`restart: unless-stopped`).

---

## 4. Mettre à jour le site après une modification du code

Sur le **PC** (Git Bash) :

```bash
cd "/d/Mes_docs_personnels/_Mon master/Mon app/sentipool"
git add .
git status                    # vérifier : ni sentipool.db, ni .env, ni .venv
git commit -m "description du changement"
git push
```

Sur le **serveur** :

```bash
cd /srv/apps/sentipool
git pull
docker compose up -d --build
docker compose logs --tail=20 api
```

La base (`donnees/`) n'est pas touchée par une mise à jour.

---

## 5. Base de données

### Envoyer la base du PC vers le serveur (remplace celle du serveur)

Sur le **serveur**, arrêter l'API :

```bash
cd /srv/apps/sentipool && docker compose stop api
```

Sur le **PC** (arrêter d'abord l'API locale avec `Ctrl+C`) :

```bash
cd "/d/Mes_docs_personnels/_Mon master/Mon app/sentipool"
scp sentipool.db root@77.216.171.179:/srv/apps/sentipool/donnees/sentipool.db
```

Sur le **serveur** :

```bash
chown -R 1000:1000 /srv/apps/sentipool/donnees
cd /srv/apps/sentipool && docker compose start api
```

### Sauvegarder la base du serveur

Sur le **serveur** (copie datée, à faire avant toute manipulation) :

```bash
mkdir -p /srv/sauvegardes
cd /srv/apps/sentipool && docker compose stop api
cp donnees/sentipool.db /srv/sauvegardes/sentipool_$(date +%Y-%m-%d_%H%M).db
docker compose start api
ls -lh /srv/sauvegardes
```

Rapatrier la base du serveur sur le **PC** :

```bash
scp root@77.216.171.179:/srv/apps/sentipool/donnees/sentipool.db ./sentipool_serveur.db
```

---

## 6. Comptes et clés d'API

Créer un compte administrateur (et une clé d'API, affichée une seule fois) sur le **serveur** :

```bash
cd /srv/apps/sentipool
docker compose exec api python -m api.initialiser --email <adresse> --mot-de-passe "<mot de passe long>"
```

Le reste se fait dans l'interface, page **Accès** : créer un compte analyste, désactiver un compte,
créer ou révoquer une clé d'API (chaque désactivation ou révocation demande une confirmation).

> Le site est public : garder désactivés les comptes de test (`admin@gmail.com`,
> `analyste@gmail.com`, `analyste@gmail`) et révoquer les clés inutilisées.

---

## 7. Démonstration : envoyer des transactions comme un opérateur

1. Dans **Accès**, créer une clé d'API (par exemple « Opérateur simulé ») et la noter.
2. Sur le **PC** :

```bash
cd "/d/Mes_docs_personnels/_Mon master/Mon app/sentipool"
source .venv/Scripts/activate
python -m outils.rejouer_transactions --cle <clé_api> --url https://sentipool.77-216-171-179.sslip.io/api --lots 2 --taille 2000
```

Options : `--lots` (nombre de lots), `--taille` (transactions par lot), `--premier-step`
(pas de départ dans PaySim, 356 par défaut = début de la période de test). Les lots apparaissent
en direct dans la vue d'ensemble.

---

## 8. Appeler l'API directement

Documentation interactive : https://sentipool.77-216-171-179.sslip.io/api/docs
(`POST /score` → **Try it out** → coller la clé dans **x-api-key** → **Execute** ;
pour les routes des analystes : `POST /auth/login`, puis **Authorize** avec le jeton).

État du service :

```bash
curl -s https://sentipool.77-216-171-179.sslip.io/api/sante
```

Scorer une transaction :

```bash
curl -X POST https://sentipool.77-216-171-179.sslip.io/api/score \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <clé_api>" \
  -d '{"id_externe":"TX-000001","step":400,"type":"TRANSFER","amount":181000,
       "nameOrig":"C1305486145","oldbalanceOrg":181000,"newbalanceOrig":0,
       "nameDest":"C553264065","oldbalanceDest":0,"newbalanceDest":0}'
```

Scorer un lot (`transactions` : liste de transactions au même format) :

```bash
curl -X POST https://sentipool.77-216-171-179.sslip.io/api/score/batch \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <clé_api>" \
  -d '{"transactions":[{"step":400,"type":"CASH_OUT","amount":5000,"nameOrig":"C1","oldbalanceOrg":5000,"newbalanceOrig":0,"nameDest":"C2","oldbalanceDest":0,"newbalanceDest":5000}]}'
```

Se connecter (renvoie un jeton JWT) :

```bash
curl -X POST https://sentipool.77-216-171-179.sslip.io/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"<adresse>","mot_de_passe":"<mot de passe>"}'
```

Codes de réponse : 200 réussi · 401 clé ou jeton invalide · 404 introuvable · 409 alerte déjà
clôturée · 413 lot trop volumineux (plus de 100 000 transactions) · 422 format invalide.

---

## 9. Réglages du serveur (`.env`)

```bash
cd /srv/apps/sentipool
nano .env                                   # Ctrl+O, Entrée pour enregistrer ; Ctrl+X pour quitter
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # nouvelle clé secrète
docker compose up -d --build                # obligatoire après un changement de .env
```

Changer `SENTIPOOL_SECRET` déconnecte tous les utilisateurs (leurs jetons deviennent invalides).
Changer `DOMAINE` impose aussi de modifier l'adresse dans `/srv/proxy/Caddyfile` (section 10).

---

## 10. Caddy : adresses et ajout d'un autre projet

```bash
nano /srv/proxy/Caddyfile
cd /srv/proxy
docker compose exec caddy caddy reload --config /etc/caddy/Caddyfile
docker compose logs --tail=20 caddy         # "certificate obtained successfully" = HTTPS prêt
```

Ajouter un projet :

1. `cd /srv/apps && git clone <dépôt> <nom>` ; dans son `docker-compose.yml`, conteneurs nommés
   `<nom>-…`, réseau externe `proxy`, **aucun** port publié.
2. Ajouter dans `/srv/proxy/Caddyfile` :
   ```
   <nom>.77-216-171-179.sslip.io {
   	reverse_proxy <nom>-web:3000
   }
   ```
3. `cd /srv/apps/<nom> && docker compose up -d --build`, puis recharger Caddy (commande ci-dessus).

---

## 11. Entretien du serveur

```bash
df -h /                         # espace disque
free -h                         # mémoire
docker system df                # place prise par Docker
docker image prune -f           # supprimer les anciennes images inutilisées
ufw status                      # pare-feu : OpenSSH, 80, 443 seulement
apt update && apt -y upgrade    # mises à jour de sécurité (puis "reboot" si demandé)
```

Ne pas lancer `do-release-upgrade` (changement de version d'Ubuntu) avant la soutenance.

---

## 12. Travailler en local sur le PC

```bash
cd "/d/Mes_docs_personnels/_Mon master/Mon app/sentipool"
source .venv/Scripts/activate
uvicorn api.main:app --port 8000            # API → http://localhost:8000/docs
```

Dans une seconde fenêtre :

```bash
cd "/d/Mes_docs_personnels/_Mon master/Mon app/sentipool/frontend"
npm run dev                                 # interface → http://localhost:3000
```

Version optimisée (plan B de la soutenance) : `npm run build` puis `npm run start`.
Tests : `python -m pytest tests`.

---

## 13. Dépannage

| Symptôme | Commandes |
|---|---|
| Le site ne s'ouvre pas | `docker ps` ; `ufw status` ; `cd /srv/proxy && docker compose up -d` |
| « Le serveur SentiPool ne répond pas » | `cd /srv/apps/sentipool && docker compose logs --tail=50 api` ; `docker compose restart api` |
| Erreur 502 | `docker network inspect proxy` (les trois conteneurs doivent y figurer) ; `docker compose up -d` dans `/srv/apps/sentipool` |
| Pas de cadenas HTTPS | `cd /srv/proxy && docker compose logs caddy` ; vérifier l'adresse dans le `Caddyfile` |
| L'API ne trouve pas la base | `ls -la /srv/apps/sentipool/donnees` ; `chown -R 1000:1000 /srv/apps/sentipool/donnees` |
| `network proxy … could not be found` | `docker network create proxy` |
| Disque plein | `docker image prune -f` ; `docker builder prune -f` |

---

## 14. Le jour de la soutenance

```bash
ssh root@77.216.171.179
docker ps
curl -s https://sentipool.77-216-171-179.sslip.io/api/sante
```

- Ouvrir le site, se connecter, laisser la vue d'ensemble affichée.
- Préparer la commande de la section 7 pour envoyer un lot en direct.
- Plan B : version locale (section 12) et captures d'écran, si le réseau de la salle tombe.

## 15. Après la soutenance

```bash
scp root@77.216.171.179:/srv/apps/sentipool/donnees/sentipool.db ./sentipool_serveur.db
```

Puis résilier le serveur dans l'espace client Contabo (sinon le contrat se renouvelle).
