# 01 — Installation sous Windows, étape par étape

> Pour quelqu'un qui n'a jamais installé un environnement de développement.
> À faire **une seule fois**, aujourd'hui. Cela prend 30 à 45 minutes.
> Vous êtes sous Windows 10/11.

---

## 1. Installer les 4 outils

Ouvrez **PowerShell** (clic droit sur le bouton Démarrer → *Terminal* ou *PowerShell*).
Copiez-collez ces lignes une par une. Attendez que chacune se termine.

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id Git.Git
winget install -e --id Microsoft.VisualStudioCode
winget install -e --id Docker.DockerDesktop
```

**Après l'installation, fermez PowerShell et rouvrez-le.** C'est indispensable pour que Windows
reconnaisse les nouvelles commandes.

---

## 2. Vérifier que tout fonctionne

Lancez ces 4 commandes. Chacune doit afficher un numéro de version.

```powershell
python --version        # doit afficher 3.11 ou plus
git --version
docker --version
code --version
```

Si l'une affiche *« n'est pas reconnu »* : fermez et rouvrez PowerShell. Si cela échoue encore,
redémarrez l'ordinateur.

---

## 3. Démarrer Docker une fois

1. Ouvrez **Docker Desktop** depuis le menu Démarrer.
2. Attendez que l'icône de la baleine arrête de bouger et affiche **« Engine running »**.
3. Laissez-le ouvert. La base de données et la blockchain tournent à l'intérieur.

Vérifiez :

```powershell
docker run --rm hello-world
```

Vous devez voir *« Hello from Docker! »*. C'est tout. Le conteneur se supprime tout seul ensuite.

> Si Docker propose d'installer **WSL 2**, acceptez, puis redémarrez l'ordinateur.

---

## 4. Créer votre dossier de travail

```powershell
cd $HOME\Desktop
mkdir workshop
cd workshop
git clone <url-de-votre-depot> Agentic-AI-Workshop
cd Agentic-AI-Workshop
```

Puis ouvrez-le dans VS Code :

```powershell
code .
```

Dans VS Code, ouvrez un terminal : menu **Terminal → New Terminal**.
**Utilisez ce terminal VS Code pour tout ce qui suit.**

---

## 5. Créer l'environnement Python (une seule fois)

Un *environnement* est une boîte privée de bibliothèques Python pour ce projet uniquement. Cela évite
de casser votre ordinateur.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Votre invite doit maintenant commencer par `(.venv)`.

> Si PowerShell refuse avec *« l'exécution de scripts est désactivée »*, lancez ceci une fois :
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```
> puis réactivez.

---

## 6. Ce que vous pouvez lancer **aujourd'hui**

Pour l'instant, le dépôt ne contient **que des documents** (`docs/`). Il n'y a pas encore
d'application. Donc il n'y a rien à lancer. C'est normal : M1 construit les fondations au jour 1.

Aujourd'hui, votre travail se limite à :
- installer les outils ci-dessus,
- lire `docs/00_START_HERE.md`,
- lire votre propre page dans `docs/TRACK4_PLAN_DETAILLE_5_PERSONNES.md`.

---

## 7. Ce que vous lancerez **après le jour 1** (aperçu)

Quand M1 aura poussé les fondations, toute l'équipe utilisera ces 5 commandes.
Inutile de les mémoriser maintenant — elles sont répétées ici pour éviter la surprise.

```powershell
# 1. démarrer les boîtes : base de données, cache, blockchain
docker compose up -d

# 2. créer les tables de la base
python manage.py migrate

# 3. remplir la base avec des données fictives mais réalistes
python manage.py seed_demo --reset

# 4. démarrer le site
python manage.py runserver

# 5. l'ouvrir
start http://localhost:8000
```

Ce que fait chaque ligne :

| Commande | En mots simples |
|---|---|
| `docker compose up -d` | Démarre la base de données et la fausse blockchain en arrière-plan |
| `migrate` | Crée les tables (comme créer des feuilles dans un tableur) |
| `seed_demo` | Remplit les tables : 3 villes, 200 citoyens, 20 projets |
| `runserver` | Démarre le site sur votre ordinateur |
| `start http://...` | L'ouvre dans le navigateur |

---

## 8. Votre première commande, selon votre rôle

### M1 — fondations
```powershell
# Jour 1 : créer docker-compose.yml, puis :
docker compose up -d
docker compose ps          # 3 services doivent afficher "running"
```

### M2 — portes API
```powershell
# Jour 2 : après que M1 a poussé les modèles
python manage.py runserver
start http://localhost:8000/api/v1/proposals/
```

### M3 — capteurs et détecteur
```powershell
# Jour 1 : écrire le .proto, puis générer le code
python -m grpc_tools.protoc -I grpc_service/protos --python_out=grpc_service/generated --grpc_python_out=grpc_service/generated grpc_service/protos/works_progress.proto
```

### M4 — le cerveau
```powershell
# Jour 2 : lancer l'organigramme sur une phrase
python -m agents.run --text "n7ebbou tari9 fikrina" --municipality KAS --thread demo-1
```

### M5 — notaire et écran
```powershell
# Jour 1 : compiler le contrat
forge build
# Jour 4 : ouvrir le tableau de bord
streamlit run dashboard/app.py
```

---

## 9. Erreurs fréquentes et solutions

| Message affiché | Ce que ça veut dire | Solution |
|---|---|---|
| `python : n'est pas reconnu` | PowerShell n'a pas été redémarré | Fermer et rouvrir PowerShell |
| `l'exécution de scripts est désactivée` | Windows bloque les fichiers `.ps1` | Lancer la ligne `Set-ExecutionPolicy` de la section 5 |
| `Cannot connect to the Docker daemon` | Docker Desktop n'est pas démarré | Ouvrir Docker Desktop, attendre « Engine running » |
| `port 8000 already in use` | Un autre programme utilise le port | `python manage.py runserver 8001` |
| `ModuleNotFoundError: django` | L'environnement n'est pas activé | `.\.venv\Scripts\Activate.ps1` |
| `no such table: core_projectproposal` | Migrations non appliquées | `python manage.py migrate` |
| `permission denied` sur un fichier | Le fichier est ouvert ailleurs | Le fermer dans VS Code / Excel |

---

## 10. Règles d'or

1. **Toujours activer l'environnement d'abord** : `.\.venv\Scripts\Activate.ps1`
2. **Ne jamais commiter `.env`** — il contient des secrets. Il est dans `.gitignore`.
3. **Une branche par personne** — jamais de `push` direct sur `main`.
4. **Si ça marche chez vous mais pas chez un autre**, lancez `docker compose down -v` puis
   `docker compose up -d` et `migrate` à nouveau.
5. **Demandez après 30 minutes de blocage**, pas après 3 heures. Postez le message d'erreur exact.
