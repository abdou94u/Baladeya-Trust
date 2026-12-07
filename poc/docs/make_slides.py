"""Génère docs/Baladiya-Trust_Slides.pptx (16:9, 12 slides).

    python docs/make_slides.py
"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

BG = RGBColor(0x0B, 0x12, 0x20)
PANEL = RGBColor(0x12, 0x1C, 0x30)
INK = RGBColor(0xE8, 0xEE, 0xFC)
MUTED = RGBColor(0x8F, 0xA3, 0xC4)
GREEN = RGBColor(0x4A, 0xDE, 0x80)
BLUE = RGBColor(0x38, 0xBD, 0xF8)
WARN = RGBColor(0xFB, 0xBF, 0x24)
RED = RGBColor(0xF8, 0x71, 0x71)
LINE = RGBColor(0x24, 0x32, 0x4D)

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = prs.slide_width, prs.slide_height


def slide():
    s = prs.slides.add_slide(BLANK)
    bg = s.shapes.add_shape(1, 0, 0, W, H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG
    bg.line.fill.background()
    return s


def box(s, x, y, w, h, fill=PANEL, line=LINE, radius=None):
    shp = s.shapes.add_shape(5 if radius else 1, x, y, w, h)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(1)
    shp.shadow.inherit = False
    return shp


def text(s, x, y, w, h, value, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT, font="Segoe UI"):
    tb = s.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = value
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.name = font
    return tb


def bullets(s, x, y, w, h, items, size=17, gap=10, color=INK, bullet_color=GREEN):
    tb = s.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_top = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        dot = p.add_run()
        dot.text = "▸ "
        dot.font.size = Pt(size)
        dot.font.color.rgb = bullet_color
        dot.font.bold = True
        dot.font.name = "Segoe UI"
        body = p.add_run()
        body.text = item
        body.font.size = Pt(size)
        body.font.color.rgb = color
        body.font.name = "Segoe UI"
    return tb


def kicker(s, value, color=GREEN):
    text(s, Inches(0.8), Inches(0.5), Inches(8), Inches(0.35), value, 12, color, True)


def title(s, value, sub=None):
    text(s, Inches(0.8), Inches(0.85), Inches(11.7), Inches(1.0), value, 34, INK, True)
    if sub:
        text(s, Inches(0.8), Inches(1.75), Inches(11.5), Inches(0.6), sub, 15, MUTED)


def footer(s, n):
    text(s, Inches(0.8), Inches(7.05), Inches(6), Inches(0.3), "Baladiya-Trust · Track 4 · DS2 2026–2027", 9, MUTED)
    text(s, Inches(11.9), Inches(7.05), Inches(0.7), Inches(0.3), str(n), 9, MUTED, align=PP_ALIGN.RIGHT)


def card(s, x, y, w, h, head, body, accent=BLUE, body_size=13):
    box(s, x, y, w, h)
    bar = s.shapes.add_shape(1, x, y, Inches(0.07), h)
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent
    bar.line.fill.background()
    text(s, x + Inches(0.25), y + Inches(0.18), w - Inches(0.4), Inches(0.4), head, 15, accent, True)
    text(s, x + Inches(0.25), y + Inches(0.62), w - Inches(0.45), h - Inches(0.75), body, body_size, INK)


def table(s, x, y, w, h, rows, col_w=None, header_color=BLUE):
    shape = s.shapes.add_table(len(rows), len(rows[0]), x, y, w, h)
    tbl = shape.table
    if col_w:
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = cw
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = PANEL if r else RGBColor(0x17, 0x23, 0x3B)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)
            p = cell.text_frame.paragraphs[0]
            run = p.add_run()
            run.text = str(val)
            run.font.size = Pt(12 if r else 12)
            run.font.name = "Segoe UI"
            run.font.bold = r == 0
            run.font.color.rgb = header_color if r == 0 else INK


# ---------------------------------------------------------------- 1. titre
s = slide()
band = s.shapes.add_shape(1, 0, Inches(2.15), W, Inches(0.06))
band.fill.solid()
band.fill.fore_color.rgb = GREEN
band.line.fill.background()
text(s, Inches(0.9), Inches(1.1), Inches(11.5), Inches(0.5), "DS2 2026–2027 · CAPSTONE · TRACK 4", 14, GREEN, True)
text(s, Inches(0.9), Inches(2.45), Inches(11.5), Inches(1.2), "Baladiya-Trust", 54, INK, True)
text(s, Inches(0.9), Inches(3.7), Inches(11.2), Inches(1.0),
     "Quand l'argent part, la preuve reste.", 26, BLUE, True)
text(s, Inches(0.9), Inches(4.6), Inches(11.2), Inches(1.4),
     "Budget participatif municipal · darja · quadratic funding · télémétrie gRPC\n"
     "agent LangGraph · preuve de résidence · registre keccak · dashboard live",
     15, MUTED)
text(s, Inches(0.9), Inches(6.6), Inches(11), Inches(0.4), "[Prénom Nom] · [Numéro d'étudiant] · décembre 2026", 12, MUTED)

# ---------------------------------------------------------------- 2. problème
s = slide()
kicker(s, "LE PROBLÈME")
title(s, "Voter ne suffit pas si personne ne vérifie")
card(s, Inches(0.8), Inches(2.1), Inches(3.7), Inches(3.9), "1 · La voix se perd",
     "Les demandes arrivent en darja, à l'oral, dans plusieurs formulations.\n\nSans normalisation ni déduplication, les mêmes chantiers sont comptés dix fois.", BLUE)
card(s, Inches(4.8), Inches(2.1), Inches(3.7), Inches(3.9), "2 · L'argent dérape",
     "Un chantier à 6 % d'avancement peut avoir reçu 30 % du budget.\n\nLe seuil du guide : 20 points d'écart entre l'argent et le travail.", WARN)
card(s, Inches(8.8), Inches(2.1), Inches(3.7), Inches(3.9), "3 · La preuve manque",
     "Qui a voté ? Combien de fois ? Où est passé l'argent ?\n\nSans registre vérifiable, la confiance repose sur la parole.", RED)
footer(s, 2)

# ---------------------------------------------------------------- 3. solution
s = slide()
kicker(s, "LA RÉPONSE")
title(s, "Une chaîne de confiance, de la darja au registre")
steps = [
    ("Darja", "Normalisation\narabizi + cluster", BLUE),
    ("QF", "3 × 1 TND\n> 1 × 3 TND", GREEN),
    ("ZK", "Merkle +\nnullifier", BLUE),
    ("gRPC", "Télémétrie\nsignée HMAC", WARN),
    ("Agent", "6 nœuds\npayer / refuser", GREEN),
    ("Registre", "keccak +\ncontrat EVM", BLUE),
]
x = Inches(0.65)
for i, (head, body, color) in enumerate(steps):
    cx = x + Inches(i * 2.06)
    box(s, cx, Inches(2.5), Inches(1.85), Inches(2.5))
    text(s, cx, Inches(2.72), Inches(1.85), Inches(0.5), head, 18, color, True, PP_ALIGN.CENTER)
    text(s, cx + Inches(0.12), Inches(3.35), Inches(1.6), Inches(1.4), body, 12, INK, align=PP_ALIGN.CENTER)
    if i < 5:
        text(s, cx + Inches(1.87), Inches(3.35), Inches(0.2), Inches(0.5), "→", 18, MUTED)
text(s, Inches(0.8), Inches(5.5), Inches(11.7), Inches(1.0),
     "Tout tourne en local : SQLite, uvicorn, gRPC, Ganache/Anvil. Aucune clé API, aucun cloud.",
     15, MUTED, align=PP_ALIGN.CENTER)
footer(s, 3)

# ---------------------------------------------------------------- 4. architecture
s = slide()
kicker(s, "ARCHITECTURE")
title(s, "Sept couches, un seul seam métier")
rows = [
    ["Couche", "Technologie", "Rôle"],
    ["Client", "Navigateur · simulateur · n8n · MCP", "dashboard, télémétrie, automatisation"],
    ["API", "Django REST + JWT (4 rôles)", "votes, agent, registre, santé"],
    ["GraphQL", "Strawberry async + DataLoaders", "requêtes sans N+1, profondeur limitée"],
    ["Temps réel", "SSE text/event-stream", "vote / anomalie / agent / settle"],
    ["Domaine", "core/services.py", "QF, nullifier, détection, ancrage"],
    ["Chaîne", "keccak + Solidity + Anvil", "Merkle, registre, tx vérifiable"],
]
table(s, Inches(0.8), Inches(2.05), Inches(11.7), Inches(3.9), rows,
      [Inches(1.8), Inches(4.4), Inches(5.5)])
text(s, Inches(0.8), Inches(6.15), Inches(11.7), Inches(0.5),
     "Aucune vue n'écrit en base directement : tout passe par le seam, donc tout est testable sans HTTP.",
     13, GREEN, True)
footer(s, 4)

# ---------------------------------------------------------------- 5. QF
s = slide()
kicker(s, "FINANCEMENT QUADRATIQUE")
title(s, "Beaucoup de petits bat un gros")
text(s, Inches(0.8), Inches(2.0), Inches(11.5), Inches(0.7),
     "Matching = (Σ √cᵢ)² − Σ cᵢ     —     calculé en millimes entiers", 20, BLUE, True)
rows = [
    ["Contributions", "Matching brut", "Matching versé (enveloppe 1 000 TND)"],
    ["3 × 1 TND", "5 649 millimes = 5,649 TND", "5,649 TND"],
    ["1 × 3 TND", "0", "0"],
    ["35 × 40 TND", "47 600 TND", "10 000 TND (plafonné)"],
]
table(s, Inches(0.8), Inches(2.9), Inches(11.7), Inches(2.4), rows,
      [Inches(3.0), Inches(4.0), Inches(4.7)])
bullets(s, Inches(0.8), Inches(5.55), Inches(11.7), Inches(1.2), [
    "math.isqrt : aucune erreur d'arrondi flottant.",
    "L'enveloppe = min(15 % du budget municipal, 50 % du coût du projet).",
    "1 000 appels QF : 8,4 ms.",
], 14, 6)
footer(s, 5)

# ---------------------------------------------------------------- 6. ZK
s = slide()
kicker(s, "IDENTITÉ & ANTI-SYBIL")
title(s, "Prouver « je vis ici » sans se révéler")
card(s, Inches(0.8), Inches(2.1), Inches(5.7), Inches(3.9), "Arbre de Merkle keccak",
     "Chaque citoyen est une feuille : keccak(secret | commune | sel).\n\n"
     "La preuve fait ~8 nœuds et vérifie l'appartenance à la racine publiée par la commune.\n\n"
     "Une preuve de Kasserine ne peut pas être rejouée pour Sidi Bouzid.", BLUE, 14)
card(s, Inches(6.8), Inches(2.1), Inches(5.7), Inches(3.9), "Nullifier unique",
     "nullifier = keccak(secret | projet | élection).\n\n"
     "Il est stable pour un même votant et un même projet, et `unique` en base.\n\n"
     "Second vote → 409 Conflict, rejeté par la base elle-même.\n\n"
     "1 000 feuilles testées : preuve valide, altération détectée.", GREEN, 14)
footer(s, 6)

# ---------------------------------------------------------------- 7. gRPC + ML
s = slide()
kicker(s, "TÉLÉMÉTRIE & DÉTECTION")
title(s, "Le chantier parle, la machine vérifie")
card(s, Inches(0.8), Inches(2.05), Inches(3.7), Inches(4.0), "gRPC signé",
     "StreamProgress(PROGRESS, SPEND, PHOTO, GEO)\n\n"
     "HMAC-SHA256 par paquet.\n\n"
     "Paquet falsifié → rejeté, jamais écrit.\n\n"
     "Serveur : :50051", WARN, 13)
card(s, Inches(4.8), Inches(2.05), Inches(3.7), Inches(4.0), "Deux signaux",
     "Règles : écart > 20 % ou |z| > 3 → décision explicable.\n\n"
     "IsolationForest : score continu, corrobore les dérives lentes.\n\n"
     "Entraîné sans étiquettes.", BLUE, 13)
card(s, Inches(8.8), Inches(2.05), Inches(3.7), Inches(4.0), "Métriques honnêtes",
     "300 échantillons, 112 anomalies.\n\n"
     "Précision 0,908 · Rappel 0,964 · F1 0,935\n\n"
     "F1 macro : 0,947\n\n"
     "4 anomalies manquées / 112.", GREEN, 13)
footer(s, 7)

# ---------------------------------------------------------------- 8. agent
s = slide()
kicker(s, "AGENT LANGGRAPH")
title(s, "Six nœuds, un cycle, une décision")
nodes = [
    ("intake", "darja + cluster", BLUE),
    ("context", "QF + ZK + sybil", GREEN),
    ("ml_verify", "lag + z-score", WARN),
    ("policy_gate", "payer ?", RED),
    ("replan", "1 retry", WARN),
    ("settle", "ancrage", GREEN),
]
for i, (name, sub, color) in enumerate(nodes):
    cx = Inches(0.75) + Inches(i * 2.0)
    box(s, cx, Inches(2.35), Inches(1.75), Inches(1.25))
    text(s, cx, Inches(2.52), Inches(1.75), Inches(0.4), name, 14, color, True, PP_ALIGN.CENTER)
    text(s, cx, Inches(2.95), Inches(1.75), Inches(0.4), sub, 11, MUTED, align=PP_ALIGN.CENTER)
    if i < 5:
        text(s, cx + Inches(1.76), Inches(2.8), Inches(0.22), Inches(0.4), "→", 16, MUTED)
text(s, Inches(0.75), Inches(3.95), Inches(11.8), Inches(2.4),
     "PROP-1002 : 6 % d'avancement, 30 % décaissé → retard 24 % > 20 %\n"
     "→ replan (1 cycle) → retard persistant → escalade à l'auditeur, aucun paiement.\n\n"
     "PROP-1003 : un votant concentre 92 % → refus.\n"
     "PROP-1004 : matching 47 600 > enveloppe 10 000 → plafonné puis payé.",
     15, INK)
text(s, Inches(0.75), Inches(6.35), Inches(11.8), Inches(0.4),
     "Chaque étape est persistée dans AgentRun.steps et exposée au dashboard.", 12, MUTED)
footer(s, 8)

# ---------------------------------------------------------------- 9. blockchain
s = slide()
kicker(s, "REGISTRE & CONTRAT")
title(s, "Chaque tranche laisse une trace vérifiable")
card(s, Inches(0.8), Inches(2.1), Inches(5.7), Inches(3.8), "Chaîne de hachages locale",
     "commitment = keccak(prev | payload)\n\n"
     "Toute modification d'une entrée casse verify_chain().\n\n"
     "Fonctionne même sans nœud EVM.", BLUE, 14)
card(s, Inches(6.8), Inches(2.1), Inches(5.7), Inches(3.8), "Contrat BaladiyaTreasury",
     "releaseTranche / recordTranche\n\n"
     "verifyResidency(leaf, proof)\n\n"
     "usedNullifiers, registryRoot, VoteCast, TrancheReleased.\n\n"
     "Déployé sur Ganache/Anvil : tx_hash réel, on_chain = True.", GREEN, 14)
text(s, Inches(0.8), Inches(6.2), Inches(11.7), Inches(0.5),
     "Sans EVM joignable, le PoC retombe proprement sur la chaîne locale : la démo ne casse jamais.",
     13, WARN, True)
footer(s, 9)

# ---------------------------------------------------------------- 10. dashboard
s = slide()
kicker(s, "TEMPS RÉEL & INTERFACES")
title(s, "Le dashboard, GraphQL et MCP")
card(s, Inches(0.8), Inches(2.05), Inches(3.7), Inches(4.0), "Dashboard",
     "Carte des communes\nCourbes d'avancement\nTrace de l'agent\nVérificateur de tx\nFlux SSE live\n\n"
     "HTML/JS autonome, zéro dépendance.", GREEN, 13)
card(s, Inches(4.8), Inches(2.05), Inches(3.7), Inches(4.0), "GraphQL",
     "Strawberry async\nDataLoaders par relation\n\n"
     "5 communes + 44 projets\n= 4 requêtes SQL\n\n"
     "Même nombre avec 2 ou 20 projets.", BLUE, 13)
card(s, Inches(8.8), Inches(2.05), Inches(3.7), Inches(4.0), "MCP & n8n",
     "2 ressources : budget, règles QF\n2 outils : matching, coût au m²\n\n"
     "estimate_works_cost('voirie', 100, 'Kasserine') = 19 800 TND\n\n"
     "n8n : webhook → agent → branche policy_ok.", WARN, 13)
footer(s, 10)

# ---------------------------------------------------------------- 11. résultats
s = slide()
kicker(s, "RÉSULTATS")
title(s, "Ce qui est prouvé, et comment")
rows = [
    ["Indicateur", "Valeur", "Preuve"],
    ["Tests automatisés", "62 · OK", "manage.py test"],
    ["QF 3×1 / 1×3", "5,649 TND / 0", "test + API"],
    ["F1 macro (ML)", "0,947", "ml_report.json"],
    ["GraphQL N+1", "4 requêtes SQL constants", "test N+1"],
    ["Merkle 1 000 feuilles", "preuves valides", "test blockchain"],
    ["Agent (régime établi)", "~240 ms", "mesure locale"],
    ["Ancrage on-chain", "tx réelle vérifiée", "Ganache + Web3"],
]
table(s, Inches(0.8), Inches(2.0), Inches(11.7), Inches(4.2), rows,
      [Inches(4.2), Inches(4.0), Inches(3.5)])
text(s, Inches(0.8), Inches(6.4), Inches(11.7), Inches(0.4),
     "Les chiffres sont mesurés, pas estimés. Les limites sont dans docs/METRICS.md.", 12, MUTED)
footer(s, 11)

# ---------------------------------------------------------------- 12. périmètre
s = slide()
kicker(s, "PÉRIMÈTRE & SUITE")
title(s, "Ce qui est réel, ce qui est simulé")
bullets(s, Inches(0.8), Inches(2.0), Inches(5.6), Inches(4.2), [
    "Réel : QF en millimes, nullifier keccak, Merkle, registre, contrat EVM, gRPC HMAC, agent LangGraph, SSE, GraphQL, MCP.",
], 14, 8, INK, GREEN)
bullets(s, Inches(6.8), Inches(2.0), Inches(5.6), Inches(4.2), [
    "Simulé : STT darja (texte saisi), embeddings (trigrammes + séquence), circuit zk-SNARK (Merkle + nullifier = ZK-style), télémétrie (simulateur).",
], 14, 8, INK, WARN)
text(s, Inches(0.8), Inches(4.75), Inches(11.7), Inches(0.7),
     "Suite : voix darja réelle, circuit zk-SNARK, broker SSE persistant, données de chantier réelles.",
     16, BLUE, True)
text(s, Inches(0.8), Inches(5.9), Inches(11.7), Inches(0.9),
     "Merci.", 40, INK, True)
text(s, Inches(0.8), Inches(6.7), Inches(11.7), Inches(0.4),
     "Questions ?", 15, MUTED)
footer(s, 12)

out = Path(__file__).resolve().parent / "Baladiya-Trust_Slides.pptx"
prs.save(out)
print("written", out, len(prs.slides.__iter__.__self__._sldIdLst), "slides")
