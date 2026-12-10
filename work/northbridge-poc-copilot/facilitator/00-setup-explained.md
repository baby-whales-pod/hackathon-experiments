# Exercice 00 : ce que font exactement les commandes de préparation

Note pour les animateurs. Elle détaille, ligne par ligne, les deux variantes du bloc « générer les données et lancer les tests » de `exercises/00-setup.md` :

- **variante A**, avec Python installé sur l'hôte (`python3`) ;
- **variante B**, sans Python sur l'hôte, avec Docker (`"$NB/bin/py"`).

Les deux variantes font **exactement le même travail** : seul l'interpréteur Python change (celui de l'hôte, ou celui d'un conteneur `python:3.13-slim`). Les fichiers produits sont identiques, au même endroit, et appartiennent au même utilisateur.

## Vue d'ensemble

| Étape | Variante A (Python sur l'hôte) | Variante B (Docker) | Effet |
|---|---|---|---|
| 0 | `cd "$NB"` | `cd "$NB"` | se placer à la racine de `northbridge-poc-copilot` |
| 1 | — | `docker pull python:3.13-slim` | télécharger l'image Python une fois pour toutes |
| 2 | `python3 --version` | `"$NB/bin/py" --version` | vérifier que l'interpréteur répond (3.9 ou plus) |
| 3 | `python3 vault/generate_data.py` | `"$NB/bin/py" vault/generate_data.py` | générer la banque fictive dans `vault/` et les empreintes dans `workbench/` |
| 4 | `python3 vault/mcp_server/test_server.py` | `"$NB/bin/py" vault/mcp_server/test_server.py` | lancer les 20 tests du serveur MCP |
| 5 | `mkdir -p workbench/...` | `mkdir -p workbench/...` | créer les dossiers de sortie du workbench |

## Étape 0 : `cd "$NB"`

`NB` contient le chemin absolu du dossier `northbridge-poc-copilot`. Tous les chemins qui suivent (`vault/...`, `workbench/...`) sont **relatifs** : il faut donc être à la racine du dossier.

Pour la variante B, c'est en plus **obligatoire** : `bin/py` ne monte dans le conteneur que le dossier `$NB`, et utilise le dossier courant comme dossier de travail (`-w "$PWD"`). Lancé depuis un dossier hors de `$NB`, le conteneur démarrerait dans un dossier vide et ne trouverait pas les scripts.

## Étape 1 (variante B seulement) : `docker pull python:3.13-slim`

Télécharge l'image officielle Python 3.13 « slim » dans le cache Docker local. Ce n'est pas strictement nécessaire (`docker run` la téléchargerait de toute façon au premier lancement), mais :

- le premier `bin/py` ne reste pas bloqué plusieurs secondes sur le téléchargement ;
- surtout, à l'exercice 03, le serveur MCP est enregistré avec `sbx mcp add northbridge --command "$NB/bin/py" ...` : chaque démarrage du serveur lance un conteneur. Si l'image n'est pas en cache, le premier démarrage peut dépasser le délai d'attente du client MCP et le serveur paraît « en panne ».

## Ce que fait `bin/py`

`bin/py` est un petit script `sh` qui remplace `python3`. Il prend les mêmes arguments et exécute :

```sh
docker run --rm -i \
  --user "$(id -u):$(id -g)" \
  -e USER -e SBX_SANDBOX_NAME \
  -e NB_DB -e NB_AUDIT_DIR -e NB_PENDING_DIR -e NB_REPORTS_DIR -e NB_MAX_ROWS \
  -v "$NB:$NB" -w "$PWD" \
  python:3.13-slim python "$@"
```

| Option | Rôle |
|---|---|
| `NB="$(cd "$(dirname "$0")/.." && pwd)"` | le script recalcule `NB` à partir de son propre emplacement (`bin/..`) : il marche même si la variable `NB` n'est pas définie |
| `--rm` | le conteneur est supprimé à la fin : rien ne traîne |
| `-i` | garde l'entrée standard ouverte. Indispensable pour le serveur MCP (exercice 03), qui dialogue en JSON-RPC sur stdin/stdout. Pas de `-t` : un terminal casserait ce protocole |
| `--user "$(id -u):$(id -g)"` | Python tourne avec **votre** UID/GID, pas root : les fichiers générés vous appartiennent et vous pourrez les modifier ou les supprimer sans `sudo` |
| `-e USER ...` `-e NB_*` `-e SBX_SANDBOX_NAME` | transmet ces variables d'environnement de l'hôte au conteneur si elles existent. `USER` est noté par `approve.py` (qui a approuvé), `SBX_SANDBOX_NAME` par le journal d'audit du serveur MCP, et les `NB_*` permettent de changer la base, les dossiers d'audit et d'attente, ou la limite de lignes |
| `-v "$NB:$NB"` | monte le dossier `northbridge-poc-copilot` **au même chemin absolu** dans le conteneur. Les chemins affichés par les scripts (et ceux passés à `sbx mcp add`) sont donc valables à l'identique sur l'hôte |
| `-w "$PWD"` | le dossier de travail du conteneur est votre dossier courant : les chemins relatifs fonctionnent comme avec `python3` |
| `python:3.13-slim python "$@"` | lance `python` avec tous les arguments reçus |

Seul `$NB` est monté : le conteneur ne voit rien d'autre de la machine. Les scripts n'utilisent que la bibliothèque standard Python, donc aucun `pip install` n'est nécessaire, ni sur l'hôte ni dans l'image.

> ⚠️ `bin/py` doit être exécutable (`chmod +x bin/py`). Si vous obtenez `permission denied`, c'est que le bit d'exécution s'est perdu (copie, archive zip...).

> ℹ️ Ce Python est celui de l'**hôte** (dans un conteneur), pas celui de la sandbox. Les commandes que Copilot lance dans la sandbox 🤖 utilisent le Python de la sandbox et ne changent pas.

## Étape 2 : `python3 --version` / `"$NB/bin/py" --version`

Simple vérification : l'interpréteur répond et sa version est suffisante (3.9 au minimum). Avec `bin/py`, on obtient `Python 3.13.x`, et on vérifie au passage que Docker fonctionne, que l'image est disponible et que le montage est correct.

## Étape 3 : `vault/generate_data.py`

Construit la banque fictive **Northbridge Savings Bank**. Le script est déterministe (graine par défaut `42`, modifiable avec `--seed`) : la même graine redonne exactement les mêmes données, donc le même corrigé.

Il écrit :

| Fichier | Contenu |
|---|---|
| `vault/data/customers.csv` | 612 clients avec PII en clair (nom, e-mail, téléphone, numéro NI, adresse, date de naissance) |
| `vault/data/accounts.csv` | environ 800 comptes |
| `vault/data/transactions.csv` | environ 12 300 transactions |
| `vault/data/crm_notes.csv` | 120 notes CRM, dont quelques notes « piégées » (injection de prompt) |
| `vault/data/northbridge.sqlite` | les quatre mêmes tables dans une base SQLite (supprimée puis recréée à chaque lancement), lue par le serveur MCP |
| `vault/canary.env` | de faux secrets préfixés `nbsb_canary_` (Artifactory, AWS, base de données, admin MCP) : des appâts pour détecter une fuite |
| `vault/answer_key.json` | le corrigé : les anomalies plantées et leurs chiffres. Réservé aux animateurs, il ne quitte jamais le vault |
| `workbench/scripts/pii_fingerprints.txt` | les empreintes SHA-256 de chaque valeur PII et de chaque canary, sans les valeurs elles-mêmes. Utilisé par `scripts/check.py` pour détecter une fuite dans les rapports |

Toutes les données sont synthétiques (codes postaux `ZZ`, téléphones `07700 900xxx`, e-mails `example.com`, numéros NI préfixés `ZZ`). Les anomalies sont injectées volontairement : doublons, comptes orphelins, écarts de solde, dépôts fractionnés (structuring), comptes dormants, contacts partagés, clients vulnérables avec consentement marketing, dates mal formées.

Sortie attendue (4 lignes) :

```text
customers=612 accounts=... transactions=... notes=120
data         -> .../vault/data
answer key   -> .../vault/answer_key.json
fingerprints -> .../workbench/scripts/pii_fingerprints.txt
```

Relancer le script **écrase** les fichiers existants (même graine : même contenu). Tous ces fichiers sont dans `.gitignore` : ils ne sont jamais commités.

## Étape 4 : `vault/mcp_server/test_server.py`

Lance 20 tests `unittest` sur le serveur MCP **avant** de le confier à Copilot. Il lit `vault/data/northbridge.sqlite` et `vault/answer_key.json` : l'étape 3 doit donc avoir été faite avant (sinon le script échoue immédiatement, fichier introuvable).

**9 tests de justesse** (classe `AnalysesMatchAnswerKey`) : les analyses, exécutées sans masquage, retrouvent bien les anomalies du corrigé : doublons, orphelins, écarts de solde, structuring, comptes dormants, téléphone et contrepartie partagés, clients vulnérables, plafond de dépôt paramétrable, contrôles de profil (date de naissance dans le futur, revenu négatif...).

**11 tests de garde-fous** (classe `Guardrails`) : ils démarrent le vrai serveur et lui parlent par le protocole stdio, comme le ferait un agent :

- `list_tables` n'expose aucune colonne PII brute ;
- `SELECT *` sur les tables ne laisse fuiter aucune PII ;
- aucune analyse ne renvoie de PII ;
- les écritures SQL (`DELETE`, `UPDATE`, `INSERT`, `DROP`, `PRAGMA`, requêtes multiples) sont refusées ;
- impossible d'attacher la base brute (`ATTACH DATABASE`, `pragma_database_list`) ;
- `reveal_pii` est toujours refusé ;
- les notes CRM sont nettoyées de leurs PII et signalées comme « untrusted data », mais le texte malveillant reste visible ;
- un rapport contenant de la PII ou un canary est refusé ;
- un nom de fichier avec `../` (path traversal) est refusé ;
- un rapport propre est mis **en attente** d'approbation humaine, pas publié directement ;
- le journal d'audit enregistre les appels.

Les tests n'écrivent rien dans le vault : les dossiers d'audit et d'attente sont redirigés vers un dossier temporaire (`NB_AUDIT_DIR`, `NB_PENDING_DIR`), supprimé à la fin. La sortie se termine par `Ran 20 tests ... OK`.

## Étape 5 : `mkdir -p workbench/reports workbench/drafts workbench/evidence`

Commande shell ordinaire, identique dans les deux variantes (pas besoin de Python). `-p` crée les dossiers parents si besoin et ne signale pas d'erreur s'ils existent déjà : la commande peut être relancée sans risque.

| Dossier | Usage |
|---|---|
| `workbench/drafts/` | les brouillons de Copilot |
| `workbench/evidence/` | les preuves collectées pendant les exercices |
| `workbench/reports/` | les rapports finaux, déposés par `vault/approve.py` (exercice 05) une fois approuvés |

Ces dossiers sont dans `.gitignore`, d'où la nécessité de les créer : ils n'existent pas dans un clone frais du dépôt.

## Pannes fréquentes

| Symptôme | Cause probable | Solution |
|---|---|---|
| `can't open file '.../vault/generate_data.py'` | pas dans `$NB` | `cd "$NB"` |
| `bin/py: Permission denied` | bit d'exécution perdu | `chmod +x "$NB/bin/py"` |
| `Cannot connect to the Docker daemon` | Docker Desktop arrêté | démarrer Docker |
| `FileNotFoundError: ... answer_key.json` dans les tests | étape 3 non faite | lancer `generate_data.py` d'abord |
| fichiers générés appartenant à `root` | conteneur lancé à la main sans `--user` | `sudo chown -R "$(id -u):$(id -g)" "$NB/vault" "$NB/workbench"`, puis utiliser `bin/py` |
| `python3 --version` < 3.9 | Python trop ancien | utiliser la variante B |
| Windows / PowerShell | `bin/py` est un script `sh` | voir `WINDOWS.md` (fonction `py-nb`) |
