# 00 — COMMENCEZ ICI (version simple)

> Lisez ceci en premier. Aucune connaissance technique n'est nécessaire.
> Si un mot vous paraît étrange, allez au **Glossaire** à la fin.
>
> Les deux autres fichiers sont le plan détaillé :
> - `TRACK4_BALADIYA_TRUST_5P.md` → l'analyse
> - `TRACK4_PLAN_DETAILLE_5_PERSONNES.md` → les tâches jour par jour
>
> **Un PoC exécutable existe déjà dans `poc/`** (Django + LangGraph + Streamlit, 14 tests).
> Voir `POC_7_JOURS.md` pour le lancer et le présenter en une semaine.
>
> Lisez-les **après** celui-ci.

---

## 1. Le projet en une phrase

Nous construisons un site web où les citoyens proposent de petits travaux publics (une route, une
école, l'éclairage), où les gens votent, où une IA vérifie que le travail est réellement fait, et où
chaque paiement est inscrit dans un registre public — **sans révéler qui a voté ni où il habite**.

C'est tout. Le reste n'est que la manière technique de réaliser ces cinq choses.

---

## 2. L'histoire (c'est tout le projet)

Voici **Amina**. Elle habite à Kasserine. La route qui mène à l'école est défoncée.

1. **Elle ouvre l'application** et parle en arabe tunisien : *« tari9 el madrasa mta3 kasserine mhabel »*
   (« la route de l'école de Kasserine est dans un sale état »).
2. **L'application transforme sa voix en texte** et comprend la demande.
3. **L'IA regroupe sa demande avec 11 demandes similaires.** Inutile de créer 12 projets séparés.
4. **Elle estime le coût** : 48 000 TND.
5. **Les citoyens votent.** La règle de vote est spéciale : 100 personnes qui donnent 1 TND chacune
   valent **plus** qu'une personne riche qui donne 100 TND. C'est le *financement quadratique*. Il
   récompense les projets populaires, pas les projets des riches.
6. **La municipalité engage une entreprise.** Les travaux commencent.
7. **Des capteurs et des photos signalent l'avancement.** L'IA compare : « vous avez reçu 30 % de
   l'argent mais le travail n'est qu'à 6 % ». Cela fait **24 % de retard** → **alerte**.
8. **L'auditeur veut payer la tranche suivante.** Avant de payer, le système prouve que les votants
   habitent réellement à Kasserine — **sans montrer l'adresse de personne**.
9. **Le paiement est inscrit sur une blockchain.** N'importe qui peut vérifier qu'il a eu lieu.
   Personne ne peut voir qui a voté.
10. **Le tableau de bord affiche tout en direct** sur un écran : carte, graphiques, étapes de l'IA,
    preuve de paiement.

**Cette histoire, c'est la démo.** Si ces 10 étapes fonctionnent, le projet est réussi.

---

## 3. Les 6 briques (et pourquoi elles existent)

Voyez le projet comme une **petite entreprise**. Chaque brique est un service.

| Brique | Ce qu'elle fait, simplement | Comparaison concrète |
|---|---|---|
| **Django** | Stocke toutes les données et applique les règles | Le bâtiment et les armoires à dossiers |
| **REST API** | La porte normale par laquelle l'application demande des données | L'accueil |
| **GraphQL** | Une seule grande demande qui ramène plusieurs choses d'un coup | Commander tout un repas au lieu de faire 5 allers-retours |
| **gRPC** | Un tuyau très rapide pour les données des capteurs | Un tapis roulant, pas un camion de livraison |
| **Agent LangGraph** | Un employé qui suit une liste de vérifications et peut revenir en arrière | Un inspecteur méticuleux |
| **Serveur MCP** | La boîte à outils de l'inspecteur, avec des outils étiquetés | Une caisse où chaque outil a un nom |
| **ML (machine learning)** | Apprend à quoi ressemble « normal », puis signale « bizarre » | Un gardien qui remarque que quelque chose cloche |
| **Blockchain** | Un cahier public que personne ne peut effacer | Un notaire |
| **Zero-Knowledge (ZK)** | Prouve un fait sans montrer les détails privés | Prouver qu'on a plus de 18 ans sans montrer sa carte d'identité |
| **Tableau de bord** | Un écran avec des cartes et des graphiques | L'écran de la salle de contrôle |
| **Docker** | Met tout dans des boîtes pour que ça tourne sur n'importe quel ordinateur | Des conteneurs maritimes |

Vous n'avez **pas** besoin de maîtriser tout cela. Chaque personne possède 2 ou 3 briques. Voir la
section 5.

---

## 4. Comment les briques communiquent (version simple)

Il n'y a que 4 conversations :

```
Capteurs ──(gRPC, rapide)──►  Django  ──(enregistre)──►  Base de données
Citoyens ──(REST / GraphQL)──►  Django  ──(demande à l'IA)──►  Agent
Agent    ──(boîte à outils)──►  MCP + Skills  ──(demande des données)──►  Django
Agent    ──(preuve de paiement)──►  Blockchain  ──(n° de transaction)──►  Tableau de bord
```

- **Capteurs → Django** : « le chantier est à 6 % ».
- **Citoyens → Django** : « je propose cette route » / « je vote ».
- **Django → Agent** : « vérifie ce projet ».
- **Agent → Blockchain** : « enregistre ce paiement ».
- **Blockchain → Tableau de bord** : « voici le numéro de preuve ».

Rien d'autre. Quand vous êtes perdu, demandez-vous : *laquelle de ces 4 flèches suis-je en train de
traiter ?*

---

## 5. Qui fait quoi (en mots simples)

Cinq personnes. Chacune possède une **partie qu'elle peut lancer et expliquer seule**.

### M1 — Le constructeur des fondations

**Vous construisez :** la base de données (où vivent les données), le système de connexion (4 types
d'utilisateurs), et l'installation « tout démarre avec une commande ».

**Pourquoi c'est important :** si c'est faux, tous les autres sont bloqués.

**Ce qu'il faut savoir :** Python de base. Vous apprendrez qu'un *modèle* Django n'est qu'une classe
Python qui devient une table de base de données.

**Vos 3 premières tâches :**
1. Créer `docker-compose.yml` avec 3 services (base de données, cache, blockchain). Lancer
   `docker compose up -d`. Vous devez voir 3 conteneurs verts.
2. Écrire `accounts/models.py` avec 4 rôles : Citoyen, Auditeur, Admin ministère, Agent IA.
3. Écrire l'endpoint de connexion. Test : un citoyen doit recevoir **403 Forbidden** sur une page
   d'auditeur.

**C'est fini quand :** un inconnu peut démarrer le projet avec 2 commandes et se connecter.

---

### M2 — Le serveur

**Vous construisez :** les portes que l'application utilise pour parler à la base de données. Deux
portes :
- **REST** = requêtes normales (créer une proposition, voter, lister les projets).
- **GraphQL** = une requête qui ramène tout un arbre (ville → projets → votes → paiements).

**Pourquoi c'est important :** sans portes, le tableau de bord et l'application n'ont rien à afficher.

**Ce qu'il faut savoir :** Python de base. Vous apprendrez qu'un *serializer* transforme une ligne
de base de données en JSON.

**Vos 3 premières tâches :**
1. Lire le schéma GraphQL figé (plan détaillé, section 4.2). Ne pas le modifier.
2. Écrire `api/serializers.py` pour Projet, Vote, Relevé, Anomalie, Reçu.
3. Écrire `graphql_api/loaders.py` pour que 20 projets ne provoquent pas 20 requêtes SQL.

**C'est fini quand :** une seule requête GraphQL renvoie une ville avec ses projets et ses votes,
rapidement.

---

### M3 — Les capteurs et le détecteur

**Vous construisez :** de faux capteurs (un simulateur), le tuyau rapide qui transporte leurs
données (gRPC), et le détecteur qui dit « ceci est anormal » (machine learning).

**Pourquoi c'est important :** l'IA a besoin de données réalistes pour détecter un retard de 24 %.

**Ce qu'il faut savoir :** Python de base et un peu de statistiques. Vous apprendrez qu'IsolationForest
trouve les lignes « bizarres » sans qu'on lui dise lesquelles sont bizarres.

**Vos 3 premières tâches :**
1. Écrire `works_progress.proto` (le format des messages). Générer le code Python en une commande.
2. Écrire le simulateur : 7 jours de données, avec 5 anomalies fictives, toujours les mêmes
   (graine = 42).
3. Entraîner le détecteur et afficher Précision, Rappel et F1 dans un rapport.

**C'est fini quand :** vous injectez un retard et le système dit « anomalie » en moins de 5 secondes.

---

### M4 — Le cerveau

**Vous construisez :** l'employé IA. C'est un **organigramme qui peut boucler** (LangGraph), une
**boîte à outils** (serveur MCP), et **3 compétences** (regrouper les propositions similaires,
calculer le vote équitable, prouver la résidence).

**Pourquoi c'est important :** c'est le cœur du projet. C'est aussi la plus grosse part de la note.

**Ce qu'il faut savoir :** Python. Vous n'avez **pas** besoin d'être expert en IA : l'IA n'est
utilisée qu'à 2 endroits (comprendre le texte, et rédiger la recommandation finale). Le reste est du
code normal.

**Vos 3 premières tâches :**
1. Écrire `agents/state.py` : les 10 informations que transporte l'organigramme.
2. Écrire l'organigramme avec 7 cases : comprendre → récupérer le budget → vérifier les capteurs →
   vérifier les règles → prouver → payer → (ou) corriger et réessayer.
3. Écrire les 3 compétences, chacune avec 2 tests.

**C'est fini quand :** vous pouvez rejouer une exécution passée par son identifiant et voir chaque
étape.

---

### M5 — Le notaire et l'écran de télévision

**Vous construisez :** le contrat blockchain (le cahier public), la preuve de vie privée (ZK), et le
tableau de bord (l'écran avec cartes et graphiques).

**Pourquoi c'est important :** c'est ce que le jury **voit**. C'est aussi la partie qui saute quand
l'équipe ne compte que 4 personnes — c'est pour cela que vous existez.

**Ce qu'il faut savoir :** Python. Vous apprendrez que Solidity est un petit langage pour écrire des
règles que personne ne peut modifier ensuite.

**Vos 3 premières tâches :**
1. Écrire `BaladiyaTreasury.sol` : voter une fois, payer une fois, ne jamais payer plus que le budget.
2. Écrire le code de preuve de Merkle : prouver « j'habite à Kasserine » sans donner l'adresse.
3. Construire le tableau de bord : une carte, un graphique d'avancement, les étapes de l'IA, et un
   vérificateur de paiement.

**C'est fini quand :** voter deux fois affiche une **erreur rouge** à l'écran, et le numéro de
paiement est visible dans le tableau de bord.

---

## 6. Les 10 jours (vue d'ensemble)

| Jour | Date | Objectif du jour | Si ça échoue… |
|---|---|---|---|
| 1 | dim. 29/11 | Figer les 4 contrats (format des messages, schéma, contrat, noms des outils) | Personne ne peut travailler en parallèle |
| 2 | lun. 30/11 | Base de données + connexion + première API + squelette de l'IA | Tout est en retard |
| 3 | mar. 01/12 | GraphQL + capteurs + MCP + vote blockchain | La démo manque de profondeur |
| 4 | mer. 02/12 | Détecteur ML + 3 compétences + tableau de bord v1 | Rien à montrer sur les anomalies |
| 5 | jeu. 03/12 | Métriques + preuve de vie privée + événements en direct | Pas d'effet « wow » |
| 6 | ven. 04/12 | **Jour d'intégration** : tout sur la même base | La démo casse |
| 7 | sam. 05/12 | Durcissement + alertes (n8n) | Des bugs sur scène |
| 8 | dim. 06/12 | Vidéo + diapositives | Pas de rendu |
| 9 | lun. 07/12 | Répétition + soutenance blanche | Vous perdez les 5 points individuels |
| 10 | mar. 08/12 | Envoyer **avant 18h00** | Zéro |

**Règle :** chaque jour à 9h00, 15 minutes : *hier / aujourd'hui / bloqué*. Chaque jour à 18h00,
10 minutes : chacun montre sa partie qui tourne.

---

## 7. Installer votre ordinateur (à faire aujourd'hui, 30–45 min)

Il vous faut 4 outils. Installez-les dans cet ordre.

| Outil | Pourquoi | Vérifier que ça marche |
|---|---|---|
| **Python 3.11+** | Le langage du projet | `python --version` |
| **Docker Desktop** | Fait tourner la base et la blockchain dans des boîtes | `docker --version` |
| **Git** | Sauvegarde et partage le code | `git --version` |
| **VS Code** | L'éditeur de code | l'ouvrir |

Ensuite :

```bash
git clone <url-de-votre-depot>
cd Agentic-AI-Workshop
```

**Important :** pour l'instant, il n'y a **aucun code applicatif** dans le dépôt, seulement ces
documents. Donc `docker compose up` ne fonctionnera pas encore. Cela marchera **après le jour 1 de
M1**.

Ce que vous pouvez faire aujourd'hui :
- Lire ce fichier en entier.
- Installer les 4 outils.
- Ouvrir le plan détaillé et lire **uniquement votre propre page**.
- Noter 3 questions pour la réunion de 9h00.

---

## 8. L'ordre de construction (ne jamais sauter une étape)

```
1. Base de données + connexion        (M1)
2. Un endpoint REST                   (M2)
3. Une requête GraphQL                (M2)
4. Simulateur + tuyau gRPC            (M3)
5. Détecteur + métriques              (M3)
6. Organigramme IA (cas normal)       (M4)
7. Boîte à outils + 3 compétences     (M4)
8. Vote + paiement blockchain         (M5)
9. Preuve de vie privée               (M5)
10. Tableau de bord                   (M5)
11. Événements en direct + alertes    (M2 + M5)
```

Si vous êtes en retard, **coupez par le bas, jamais par le haut**. L'étape 1 doit toujours marcher.

---

## 9. À quoi ressemble « terminé » (la démo de 8 minutes)

| Minute | Ce que le jury voit | Qui l'a préparé |
|---|---|---|
| 0:00 | Amina parle en darja, la proposition apparaît | M4 + M2 |
| 1:00 | 3 propositions similaires deviennent 1 | M4 |
| 2:00 | Une requête GraphQL affiche toute la ville | M2 |
| 3:00 | Un paquet capteur crée une alerte de retard 24 % | M3 |
| 4:30 | L'IA refuse, se corrige, réessaie | M4 |
| 6:00 | Le deuxième vote est **rejeté** à l'écran | M5 |
| 7:00 | Paiement enregistré, preuve visible, tableau de bord mis à jour | M5 |

Si vous savez faire ces 7 choses, vous validez. Tout le reste est du bonus.

---

## 10. Glossaire (une ligne chacun)

| Mot | Signification simple |
|---|---|
| **API** | Une porte qui permet à un programme de demander des données à un autre |
| **REST** | Le type de porte API normal et simple |
| **GraphQL** | Une porte API où vous décrivez exactement ce que vous voulez, en une seule requête |
| **gRPC** | Une porte API très rapide, utilisée entre machines |
| **JSON** | Format texte pour les données, comme `{"nom": "Amina", "ville": "Kasserine"}` |
| **Django** | Le framework Python qui contient la base de données et les règles |
| **Modèle** | Une classe Python qui devient une table de base de données |
| **Migration** | Un fichier qui met à jour la structure de la base |
| **JWT** | Un badge signé qui prouve qui vous êtes, sans interroger la base à chaque fois |
| **Rôle** | Ce qu'un utilisateur a le droit de faire (citoyen, auditeur, admin, agent) |
| **LangGraph** | Une bibliothèque pour construire un organigramme pour une IA, avec boucles et mémoire |
| **Checkpoint** | Une photo sauvegardée de l'organigramme, pour reprendre plus tard |
| **MCP** | Une façon standard de donner à une IA une boîte à outils avec des outils nommés |
| **Skill** | Une compétence réutilisable de l'agent (une classe Python) |
| **LLM** | Un modèle de langage (l'« IA » qui lit et écrit du texte) |
| **ML** | Machine learning : le programme apprend des motifs à partir d'exemples |
| **Anomalie** | Quelque chose d'anormal (un retard, un vote en double, une fausse photo) |
| **Précision / Rappel / F1** | Trois scores qui mesurent si le détecteur est bon |
| **Blockchain** | Un cahier public que personne ne peut effacer ni modifier en secret |
| **Smart contract** | Un petit programme sur la blockchain qui applique des règles automatiquement |
| **Solidity** | Le langage utilisé pour écrire des smart contracts |
| **Anvil** | Une fausse blockchain sur votre ordinateur, gratuite |
| **tx_hash** | Le numéro de reçu d'une transaction blockchain |
| **Web3.py** | La bibliothèque Python qui parle à la blockchain |
| **ZK (Zero-Knowledge)** | Prouver qu'une chose est vraie sans révéler les détails privés |
| **Preuve de Merkle** | Une preuve courte qu'un élément appartient à une grande liste, sans montrer la liste |
| **Nullificateur** | Un code à usage unique qui empêche quelqu'un de voter deux fois |
| **Docker** | Une boîte qui contient un programme et tout ce dont il a besoin |
| **SSE** | Un flux en direct, à sens unique, du serveur vers l'écran |
| **Tableau de bord** | L'écran avec cartes, graphiques et alertes |

---

## 11. Si vous vous sentez perdu

**« Je ne comprends pas toute l'architecture. »**
C'est normal. Personne ne comprend le jour 1. Comprenez **vos 2 briques** et les **4 flèches** de la
section 4. C'est suffisant.

**« Il y a trop de choses à construire. »**
Regardez la section 8. Construisez dans l'ordre. L'étape 1 d'abord. Des étapes 1 à 5 qui marchent
valent mieux que des étapes 1 à 11 cassées.

**« Je ne sais pas comment commencer ma tâche. »**
Ouvrez le plan détaillé, trouvez votre nom, lisez **uniquement le Jour 1**. Il donne le fichier exact
et la commande exacte. Ne lisez pas le jour 5.

**« Ma partie dépend de quelqu'un d'autre. »**
Codez contre les contrats figés (section 4 du plan détaillé) et utilisez une fausse version en
attendant la vraie. N'attendez jamais.

**« La démo va échouer. »**
C'est pour cela que le jour 9 existe : répétez deux fois, et enregistrez la vidéo le jour 8 pour
avoir toujours une solution de secours.

---

## 12. Checklist d'aujourd'hui (3 heures maximum)

- [ ] Lire ce fichier en entier (20 min)
- [ ] Installer Python, Docker, Git, VS Code (30 min)
- [ ] Lire **uniquement votre page** dans `TRACK4_PLAN_DETAILLE_5_PERSONNES.md` (20 min)
- [ ] Écrire vos 3 questions (5 min)
- [ ] Réunion d'équipe : répartir les 5 noms → M1 à M5 (30 min)
- [ ] Créer les 5 branches Git (10 min)
- [ ] M4 commence à écrire les 4 contrats figés ; les autres lisent et commentent (60 min)

Demain à 9h00, chacun connaît son premier fichier et sa première commande. C'est l'objectif.
