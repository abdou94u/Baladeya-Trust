# Script vidéo — Baladiya-Trust (Track 4)

**Durée cible : 7 à 8 minutes.** Format : capture d'écran + voix off.
Résolution 1080p, police du terminal agrandie (16 pt), navigateur en 1280 px.

**Avant d'enregistrer** (5 min) :

```powershell
cd poc
.\RUN_PROJECT.ps1          # démarre seed + uvicorn + gRPC (+ Ganache si présent)
```

Vérifier : dashboard ouvert, terminal 1 = serveur, terminal 2 = commandes.
Fermer les notifications. Préparer les 2 fenêtres côte à côte.

---

## 0:00 – 0:35 · Accroche

**Écran** : dashboard, carte de Tunisie, flux SSE qui respire.

> « Une municipalité tunisienne dépense des millions en travaux publics. Les
> citoyens votent, mais qui vérifie que l'argent suit le chantier ? Baladiya-Trust
> relie quatre choses : la voix des citoyens en darja, un financement
> quadratique, la télémétrie des chantiers, et un agent IA qui **refuse de payer**
> quand quelque chose ne colle pas. Tout ce que vous voyez tourne en local,
> sans clé API, sans cloud. »

---

## 0:35 – 1:20 · Architecture en une image

**Écran** : `docs/UML.md`, diagramme de composants (ou slide 3).

> « Le citoyen parle à une API REST sécurisée par JWT. GraphQL sert le tableau de
> bord avec des DataLoaders — une requête SQL par relation, pas par projet. La
> télémétrie arrive en gRPC, signée en HMAC. Un agent LangGraph à six nœuds
> décide : payer, replanifier, ou escalader. Et chaque décision est ancrée dans
> un registre keccak, avec un contrat Solidity optionnel. »

---

## 1:20 – 2:10 · Scène 1 : la proposition en darja

**Écran** : terminal 2.

```powershell
$token = (Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/auth/token/ -ContentType "application/json" -Body '{"username":"auditeur_kas","password":"Baladiya2026!"}').access
$headers = @{ Authorization = "Bearer $token" }
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/agent/run/ -Headers $headers -ContentType "application/json" -Body '{"text":"n7ebbou tari9 fikrina, el tari9 mhabel","project_code":"PROP-1001"}' | ConvertTo-Json -Depth 5
```

**Montrer** : `intake`, `category: voirie`, `source: skill`, `cluster_id`.

> « La darja est normalisée : le 7 devient h, le 9 devient q. Le skill classe la
> demande en voirie et calcule un cluster. Deux formulations proches tombent
> dans le même cluster — c'est la déduplication. »

---

## 2:10 – 2:55 · Scène 2 : le financement quadratique

```powershell
python manage.py shell -c "from core import services; print(services.qf_matching([1,1,1],1000), services.qf_matching([3],1000))"
```

**Montrer** : `5.649` puis `0.0`.

> « Trois personnes qui donnent un dinar créent cinq dinars et demi de
> financement public. Une seule personne qui donne trois dinars n'en crée aucun.
> C'est la formule quadratique, calculée en millimes entiers : zéro erreur
> d'arrondi. »

---

## 2:55 – 3:40 · Scène 3 : la preuve de résidence

```powershell
python manage.py shell -c "from core.models import Citizen; from blockchain.registry import proof_for; c=Citizen.objects.get(username='sami'); p=proof_for(c.secret,c.municipality.code); print(p['member'], len(p['proof']), p['root'][:18])"
```

Puis rejouer un vote deux fois → **409**.

> « Sami prouve qu'il appartient à l'arbre de sa commune sans révéler son
> secret : la preuve fait huit nœuds. Son nullifier est unique en base. S'il
> essaie de voter deux fois, la base le rejette — pas une vérification qu'on
> peut contourner. »

---

## 3:40 – 4:50 · Scène 4 : le chantier qui dérape

```powershell
python simulator/inject_anomalies.py --project PROP-1002 --progress 6 --disbursed 30
```

**Montrer** : `anomaly True thread grpc-…`.

```powershell
python manage.py shell -c "from core.models import Project,AgentRun,Anomaly; p=Project.objects.get(code='PROP-1002'); print(p.status, p.disbursed_pct); a=Anomaly.objects.filter(project=p).latest('detected_at'); print(a.severity,a.anomaly_type,a.lag_pct); r=AgentRun.objects.filter(trigger='GRPC_ALERT').latest('created_at'); print([s['node'] for s in r.steps]); print(r.recommendation)"
```

**Montrer** : `BLOCKED`, `CRITICAL PROGRESS_LAG 24.0`, la trace des nœuds.

> « Six pour cent d'avancement, trente pour cent d'argent déjà parti : vingt-
> quatre points de retard, au-delà du seuil de vingt. L'agent vérifie, tente une
> correction, constate que le retard persiste, et **escalade à l'auditeur**. Il
> ne paie pas. Le tableau de bord reçoit l'alerte en direct. »

Basculer sur le dashboard : l'événement `anomaly` apparaît.

---

## 4:50 – 5:40 · Scène 5 : sybil et plafond

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/agent/run/ -Headers $headers -ContentType "application/json" -Body '{"text":"controle","project_code":"PROP-1003"}' | Select-Object policy_ok, recommendation
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/agent/run/ -Headers $headers -ContentType "application/json" -Body '{"text":"controle","project_code":"PROP-1004"}' | Select-Object policy_ok, @{n='m';e={$_.qf.matching}}, @{n='raw';e={$_.qf.matching_raw}}
```

**Montrer** : `False` pour sybil ; `10000` vs `47600` pour le plafond.

> « Deux attaques : un gros votant qui simule la foule — refusé ; un matching qui
> dépasse l'enveloppe — plafonné. La politique est explicable et testée. »

---

## 5:40 – 6:40 · Scène 6 : l'ancrage et le vérificateur

```powershell
$run = Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/agent/run/ -Headers $headers -ContentType "application/json" -Body '{"text":"tari9","project_code":"PROP-1001"}'
$run.ledger
Invoke-RestMethod "http://127.0.0.1:8000/api/ledger/verify/?tx_hash=$($run.ledger.tx_hash)" | Select-Object found, verified
```

**Montrer** : `on_chain: True`, `verified: True`. Puis GraphQL :

```powershell
$q = '{"query":"{ municipality(code: \"KAS\") { name projects { code votes { count matchingTnd } } } }"}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/graphql/ -ContentType "application/json" -Body $q | ConvertTo-Json -Depth 6
```

> « La tranche est enregistrée par une vraie transaction sur la chaîne locale.
> Le vérificateur recalcule toute la chaîne de hachages. Et GraphQL répond en
> quatre requêtes SQL, quel que soit le nombre de projets. »

---

## 6:40 – 7:30 · Tests et honnêteté

**Écran** : terminal.

```powershell
python manage.py test
```

**Montrer** : `Ran 86 tests … OK`.

> « Soixante-deux tests couvrent le domaine, le GraphQL, le gRPC, le MCP, les
> skills, le Merkle et le SSE. Ce qui est simulé, je le dis clairement : la
> reconnaissance vocale darja n'est pas faite — le texte est saisi ; la preuve
> de résidence est une appartenance Merkle, pas un circuit zk-SNARK ; la
> télémétrie est générée par un simulateur. Le reste — QF, nullifier, keccak,
> contrat, agent, SSE — est réel. »

---

## 7:30 – 8:00 · Conclusion

**Écran** : dashboard.

> « Baladiya-Trust ne promet pas un gouvernement parfait. Il promet une chose :
> quand l'argent part, la preuve reste. Merci. »

---

## Check-list d'enregistrement

- [ ] `seed_demo --reset` exécuté, dashboard rechargé
- [ ] Agent lancé une fois à froid (imports) avant le chrono
- [ ] Terminal agrandi, historique vidé (`cls`)
- [ ] Notifications coupées, pas de secret affiché à l'écran
- [ ] Voix : débit lent, une idée par phrase
- [ ] Sous-titres FR si demandé par le jury
- [ ] Vidéo ≤ 8 min, export MP4 1080p
