"""Barème de coût des travaux — source unique pour l'API et le serveur MCP.

Le guide (Phase 10) expose `estimate_works_cost` comme outil MCP. La même
fonction sert maintenant l'interface web, pour que le formulaire de dépôt et
l'agent calculent exactement le même montant.
"""

COST_PER_M2 = {
    "voirie": 180.0,
    "ecole": 900.0,
    "education": 900.0,
    "eclairage": 40.0,
    "dechets": 25.0,
    "eau": 120.0,
    "autre": 100.0,
}

REGION = {"Kasserine": 1.10, "Sidi Bouzid": 1.05, "Gafsa": 1.05}

CATEGORIES = ("voirie", "education", "eclairage", "dechets", "eau", "autre")


def estimate_works_cost(category: str, surface_m2: float, governorate: str) -> dict:
    """Coût au m² par catégorie, multiplié par un coefficient régional."""
    unit = COST_PER_M2.get(category, COST_PER_M2["autre"])
    coef = REGION.get(governorate, 1.0)
    return {
        "category": category,
        "surface_m2": round(float(surface_m2), 2),
        "governorate": governorate,
        "unit_cost_tnd_m2": unit,
        "coef": coef,
        "estimated_cost_tnd": round(unit * float(surface_m2) * coef, 2),
    }
