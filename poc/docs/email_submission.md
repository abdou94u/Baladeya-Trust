# Email de soumission — à copier-coller

**À :** homework.isg@gmail.com
**Objet :** DS2 2026–2027 — Track 4 Baladiya-Trust — Soumission finale

---

Bonjour,

Je vous adresse ma soumission pour le capstone DS2 2026–2027, **Track 4 —
Baladiya-Trust**.

**Contenu de la soumission**

- `Baladiya-Trust_Track4.zip` — code source complet, base de démonstration,
  tests automatisés, documentation.
- `Baladiya-Trust_Slides.pptx` — support de présentation (12 slides).
- Vidéo de démonstration (7–8 min) : **[lien à insérer — Drive/WeTransfer]**

**Ce que le projet démontre, de bout en bout**

1. Une proposition de chantier saisie en darja est normalisée, catégorisée et
   dédupliquée.
2. Les citoyens votent en **quadratic funding** : trois contributions de 1 TND
   créent 5,649 TND de matching, une seule de 3 TND n'en crée aucun.
3. Une preuve de résidence **Merkle + nullifier** empêche le double vote.
4. La télémétrie de chantier arrive en **gRPC** signé (HMAC).
5. Un **agent LangGraph** à 6 nœuds détecte un retard supérieur à 20 %,
   replanifie une fois, puis **refuse de payer** et escalade à l'auditeur.
6. Chaque tranche payée est ancrée dans un registre **keccak**, avec une
   transaction réelle sur un EVM local (contrat Solidity `BaladiyaTreasury`).
7. Un **dashboard temps réel** (SSE) affiche carte, courbes, trace de l'agent et
   vérificateur de transaction.

**Vérification rapide**

```powershell
cd poc
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py seed_demo --reset
python manage.py test        # 86 tests, OK
python -m uvicorn config.asgi:application --host 127.0.0.1 --port 8000
```

Le README détaille chaque commande. Les scénarios de démonstration sont dans
`docs/DEMO_SCENES.md`.

**Périmètre assumé**

Le PoC est honnête sur ses frontières : le financement quadratique, le
nullifier, l'arbre de Merkle, la chaîne de hachages, le contrat, l'agent et le
SSE sont réels et testés ; la reconnaissance vocale darja, les embeddings et le
circuit zk-SNARK sont hors périmètre et remplacés par des équivalents
déterministes (texte saisi, trigrammes, Merkle + nullifier).

Je reste disponible pour l'oral du 9 au 11 décembre.

Bien cordialement,

**[Prénom Nom]**
**[Numéro d'étudiant]**
**[Téléphone]**
**[Email]**

---

## Checklist avant envoi

- [ ] Objet exact : `DS2 2026–2027 — Track 4 Baladiya-Trust — Soumission finale`
- [ ] Destinataire : `homework.isg@gmail.com`
- [ ] Pièce jointe 1 : `Baladiya-Trust_Track4.zip` (ouvrir le ZIP et vérifier
      qu'il contient `README.md` et `manage.py`)
- [ ] Pièce jointe 2 : `Baladiya-Trust_Slides.pptx`
- [ ] Lien vidéo accessible **sans compte** (tester en navigation privée)
- [ ] Nom, numéro d'étudiant, téléphone renseignés
- [ ] Relecture orthographique
- [ ] Envoi avant **17:00 le 8 décembre 2026** (marge sur la limite de 18:00)
- [ ] Conserver une copie du mail envoyé (preuve d'envoi)
