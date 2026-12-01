# SentiPool — Système de détection d'anomalies transactionnelles

Prototype du mémoire de Master II (UJKZ / IBAM) : architecture hybride non supervisée
Isolation Forest + autoencodeur, avec seuillage adaptatif (SOM), exposée par une API FastAPI
et une interface de supervision Next.js.

## Arborescence

```
sentipool/
├── data/
│   ├── raw/            ← placer ici le CSV PaySim
│   └── processed/      ← fichiers produits par la préparation
├── artefacts/          ← préprocesseur, modèles, paramètres (phase 1 → phase 2)
├── ml/                 ← pipeline de la phase 1
│   ├── config.py       paramètres (chemins, découpage, graine)
│   ├── features.py     chargement, contrôles, variables, découpage, mise à l'échelle
│   ├── preparer_donnees.py   étape 1 : préparation complète
│   ├── modeles.py      Isolation Forest (scikit-learn) et autoencodeur (PyTorch)
│   ├── entrainer_modeles.py  étape 2 : apprentissage des deux modèles
│   ├── hybride.py      mise à l'échelle par rang et combinaison α·s_IF + (1−α)·s_AE
│   ├── seuillage.py    seuil fixe et seuil adaptatif par SOM
│   ├── calibrer_evaluer.py   étape 3 : calibrage et évaluation H1 / H2
│   └── evaluation.py   métriques (AUC-ROC, AUC-PR, F1, MCC, FAR, coût…)
├── api/                ← API FastAPI (phase 2)
│   ├── main.py         application, chargement du modèle, enregistrement de la version
│   ├── moteur.py       moteur de scoring (réutilise ml/)
│   ├── services.py     traitement d'une transaction ou d'un lot
│   ├── modeles_bd.py   tables (diagramme de classes)
│   ├── securite.py     mots de passe, jetons JWT, clés d'API
│   ├── schemas.py      formats d'entrée / sortie
│   ├── routes/         scoring, authentification, alertes, administration
│   └── initialiser.py  création des comptes et d'une clé d'API
├── outils/             ← rejeu de transactions et test de charge (H3)
├── frontend/           ← interface de supervision Next.js (phase 2)
├── notebooks/          ← exploration (à venir)
└── tests/              ← tests automatiques
```

## Installation (Windows, sans Docker)

Prérequis : Python 3.14 (ou 3.11 à 3.13).

```powershell
cd "C:\Users\AGITEX\Documents\Mes_docs_personnels\_Mon master\Mon app\sentipool"
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
```

## Étape 1 — Préparation des données

1. Copier le fichier PaySim dans `data\raw\`.
   Nom attendu : `PS_20174392719_1491204439457_log.csv` (sinon, utiliser `--fichier`).
2. Lancer :

```powershell
python -m ml.preparer_donnees
```

Options utiles :

| Option | Effet |
| --- | --- |
| `--nrows 500000` | essai rapide sur les 500 000 premières lignes |
| `--fichier chemin\vers\fichier.csv` | autre nom ou emplacement du CSV |
| `--mode pas_de_temps` | coupe à 60 % / 80 % des pas de temps au lieu de 60 % / 80 % des transactions |

Résultats dans `data\processed\` et `artefacts\preprocesseur.joblib`, avec un rapport
chiffré dans `data\processed\rapport_preparation.json` (utile pour le chapitre 4).

### Ce que fait la préparation

1. **Contrôle** : valeurs manquantes, doublons, montants négatifs, cohérence des soldes.
2. **Nettoyage** : retrait des lignes inexploitables, tri chronologique.
3. **20 variables** :
   - montants et soldes en échelle logarithmique ;
   - écarts comptables d'origine et de destination ;
   - part du solde engagée ;
   - historique des comptes (transactions antérieures), à la place des identifiants ;
   - indicateurs : solde vidé, destinataire marchand, soldes du destinataire nuls ;
   - heure de la journée (sinus / cosinus) ;
   - type d'opération (one-hot).
4. **Découpage temporel** 60 / 20 / 20.
5. **Mise à l'échelle robuste**, ajustée sur l'entraînement seulement.

**Règle non supervisée :** `isFraud` n'est jamais une variable d'entrée. Les étiquettes ne sont
écrites que pour la validation et le test (`*_y.parquet`) ; aucun fichier d'étiquettes n'existe
pour l'entraînement.

## Étape 2 — Apprentissage des modèles

```powershell
pip install -r requirements.txt      # ajoute PyTorch
python -m ml.entrainer_modeles
```

| Option | Effet |
| --- | --- |
| `--max-lignes 500000` | essai rapide sur un sous-échantillon de l'entraînement |
| `--arbres 300` | nombre d'arbres d'Isolation Forest (défaut 200) |
| `--epoques 30` | nombre maximal d'époques de l'autoencodeur (défaut 20, arrêt anticipé) |

- **Isolation Forest** : 200 arbres, sous-échantillons de 256 transactions.
- **Autoencodeur** : 20 → 16 → 8 → 4 → 8 → 16 → 20, perte MSE, optimiseur Adam.
  L'arrêt anticipé se règle sur 10 % des données d'entraînement, sans étiquette.
- Les deux modèles apprennent sur l'entraînement uniquement.
- Les scores de validation sont mesurés (AUC-ROC, AUC-PR) pour un contrôle intermédiaire.
- Les scores du test sont calculés et enregistrés, mais **pas évalués** : le test est réservé à
  l'évaluation finale de H1 et H2.

Résultats : `artefacts\isolation_forest.joblib`, `artefacts\autoencodeur.pt`,
`data\processed\{validation,test}_scores.parquet`, `data\processed\rapport_entrainement.json`.

## Étape 3 — Calibrage et évaluation finale (H1, H2)

```powershell
pip install -r requirements.txt      # ajoute MiniSom
python -m ml.calibrer_evaluer
```

**Réglages, sur la validation uniquement :**

1. One-Class SVM (baseline), appris sur 20 000 transactions d'entraînement.
2. Mise à l'échelle des deux scores par rang (sans étiquette), puis choix de α qui maximise l'AUC-PR.
   Une variante par empilement (régression logistique sur les deux scores) sert de comparaison.
3. Seuil fixe de référence : celui qui maximise le F1.
4. Seuil adaptatif : réglage de k (voir ci-dessous) qui maximise le F1.

**Mesure, sur le test uniquement, sans aucun réglage :**

- **H1** : IF seul, AE seul, One-Class SVM, hybride pondéré, hybride par empilement.
  Métriques : précision, rappel, F1, AUC-ROC, AUC-PR, taux de fausses alertes à rappel 90 %.
- **H2** : seuil fixe contre seuil adaptatif, par lots de 24 pas de temps.
  Métriques : précision, rappel, F1, MCC, taux de fausses alertes, alertes par lot, coût pondéré
  (50 par fraude manquée, 1 par alerte inutile) et stabilité du seuil.

**Seuil adaptatif (SOM)**, pour chaque lot :

1. Une carte 8 × 8 regroupe les couples de scores du lot.
2. Les unités les plus peuplées, qui couvrent 90 % des transactions, représentent le
   comportement normal du lot.
3. On y mesure la moyenne μ et l'écart-type σ du score hybride exprimé en « surprise »
   t = −ln(1 − s).
4. Le seuil du lot vaut 1 − exp(−(μ + k·σ)).
5. Un lot de moins de 200 transactions garde le dernier seuil connu.

**Variante robuste (v2)**, évaluée à côté de la v1 :

- médiane et écart absolu médian (MAD) au lieu de la moyenne et de l'écart-type ;
- profil du lot rapproché d'un profil de référence mesuré sur la validation, avec le poids
  w = n / (n + 50 000) : plus le lot est petit, plus il s'appuie sur la référence.

C'est la v2 qui est enregistrée dans `artefacts\calibrage.json` pour l'API.

Résultats : `data\processed\resultats_H1.csv`, `resultats_H2.csv`, `lots_H2.csv` (détail par lot),
`grille_alpha.csv`, `grille_k.csv`, `rapport_evaluation.json`, et `artefacts\calibrage.json`
(repris par l'API).

## Étape 4 — API de scoring (FastAPI)

Prérequis : les étapes 1 à 3 ont produit les artefacts dans `artefacts\`.

```bash
pip install -r requirements.txt
python -m api.initialiser --email admin@sentipool.local --mot-de-passe "Admin12345" \
       --analyste-email analyste@sentipool.local --analyste-mot-de-passe "Analyste123"
uvicorn api.main:app --port 8000
```

`api.initialiser` crée la base (`sentipool.db`, SQLite), les deux comptes et **une clé d'API,
affichée une seule fois : la noter**. Documentation interactive : <http://localhost:8000/docs>.

| Route | Accès | Rôle |
| --- | --- | --- |
| `POST /score` | clé d'API (`X-API-Key`) | score d'une transaction, seuil = dernier seuil adaptatif connu |
| `POST /score/batch` | clé d'API | score d'un lot, seuil adaptatif calculé sur le lot (SOM v2) |
| `POST /auth/login` | — | connexion, renvoie un jeton JWT |
| `GET /alerts` | analyste, admin | alertes triées par score ; filtres `statut`, `score_min`, `type`, `debut`, `fin` |
| `GET /alerts/{id}` | analyste, admin | détail : transaction, scores IF / AE / hybride, seuil, qualifications |
| `POST /alerts/{id}/qualification` | analyste, admin | verdict ; 409 si l'alerte est déjà clôturée |
| `GET /models`, `GET /stats` | admin | versions de modèles ; volumétrie et temps de réponse |
| `GET/POST/PATCH /users`, `GET/POST/DELETE /api-keys` | admin | comptes et clés d'API |
| `GET /sante` | — | état de l'API et version du modèle chargé |

Règles de seuil (diagrammes de séquence) :

- lot d'au moins 200 transactions → seuil adaptatif SOM v2 ;
- lot plus petit ou transaction unitaire → dernier seuil adaptatif connu ;
- aucun lot encore traité → seuil fixe de référence.

Variables d'environnement utiles : `SENTIPOOL_BD` (ex. PostgreSQL),
`SENTIPOOL_SECRET` (clé des jetons), `SENTIPOOL_CORS` (origine de l'interface).

### Alimenter la base et mesurer H3

Dans un second terminal, API lancée :

```bash
python -m outils.rejouer_transactions --cle sp_xxx --lots 5 --taille 2000
python -m outils.test_charge --cle sp_xxx
```

- `rejouer_transactions` envoie des transactions PaySim de la période de test, sans `isFraud`,
  comme le ferait un système source.
- `test_charge` mesure le temps de réponse : requêtes unitaires avec 1, 5, 10 et 20 clients
  simultanés, puis lots de 100 à 10 000 transactions. Résultats dans
  `data\processed\resultats_H3.csv`.

## Étape 5 — Interface de supervision (Next.js)

Prérequis : Node.js 20.9 ou plus récent (`node --version`) et l'API lancée sur le port 8000.

```bash
cd frontend
npm install
npm run dev
```

Pile : Next.js, Tailwind CSS 4, icônes Font Awesome, graphiques Recharts, SWR pour le cache des données
(les pages déjà visitées s'affichent immédiatement puis se mettent à jour ; tableau de bord actualisé toutes
les 10 s). Pour une démonstration, préférer la version optimisée : `npm run build` puis `npm run start`,
où la navigation entre pages est instantanée.

Ouvrir <http://localhost:3000> et se connecter avec un des comptes créés par `api.initialiser`.

| Page | Rôle | Contenu |
| --- | --- | --- |
| Connexion | tous | identifiant et mot de passe (jeton JWT) |
| Vue d'ensemble | tous | indicateurs, historique des lots (alertes, seuil, durée), file prioritaire, dernières décisions |
| Alertes | tous | files par statut, recherche, filtres, tri ; panneau latéral de détail et de qualification (flèches haut/bas) |
| Détail d'une alerte | tous | montant, analyse du score face au seuil, mouvement de fonds, historique du compte, décision |
| Activité | administrateur | volumes, temps de réponse, durée par lot, décisions des analystes |
| Modèles | administrateur | configuration de la version en production, comparaison des détecteurs et des stratégies de seuil |
| Accès | administrateur | comptes et clés d'API des systèmes sources |

Recherche globale : Ctrl K, par référence de transaction ou numéro de compte.

Pour une version optimisée : `npm run build` puis `npm run start`. Si l'API n'est pas sur
`http://localhost:8000`, créer dans `frontend\` un fichier `.env.local` contenant par exemple
`NEXT_PUBLIC_API_URL=http://192.168.1.10:8000`.

## Tests

```powershell
python -m pytest tests
```
