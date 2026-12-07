"""Serveur MCP BaladiyaTreasury : 2 ressources + 2 outils (Phase 10).

Lancement :
    python -m mcp_server.baladiya_treasury_mcp

Inspection interactive (Node requis) :
    npx @modelcontextprotocol/inspector python -m mcp_server.baladiya_treasury_mcp
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

try:  # mcp < 2
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("BaladiyaTreasuryMCP")
except ModuleNotFoundError:  # mcp >= 2 : FastMCP renommé MCPServer
    from mcp.server.mcpserver import MCPServer

    mcp = MCPServer("BaladiyaTreasuryMCP")

from core.estimates import COST_PER_M2, REGION, estimate_works_cost as _estimate  # noqa: E402
from core.models import Municipality  # noqa: E402
from core.services import (  # noqa: E402
    municipality_budget,
    normalize_matchings,
    qf_matching_millimes,
)


@mcp.resource("baladiya://municipality/{code}/budget-envelope")
def budget_envelope(code: str) -> str:
    """Enveloppe annuelle, consommée et disponible, par catégorie (TND)."""
    return json.dumps(municipality_budget(code))


@mcp.resource("baladiya://municipality/{code}/qf-rules")
def qf_rules(code: str) -> str:
    """Règles du financement quadratique pour cette municipalité."""
    municipality = Municipality.objects.get(code=code)
    annual = float(municipality.annual_budget_tnd)
    return json.dumps(
        {
            "code": code,
            "citizen_cap_tnd": round(annual * 0.10, 2),
            "matching_ratio": 0.15,
            "total_matching_budget_tnd": round(annual * 0.05, 2),
        }
    )


@mcp.tool()
def compute_quadratic_matching(
    contributions: list[float], budget: float, envelope: float
) -> dict:
    """QF en millimes : racines entières, plafond d'enveloppe, normalisation budget."""
    contributions_millimes = [int(round(c * 1000)) for c in contributions]
    matching, capped = qf_matching_millimes(
        contributions_millimes, int(round(envelope * 1000))
    )
    final = normalize_matchings([matching], int(round(budget * 1000)))[0]
    return {
        "matching_millimes": final,
        "capped": capped,
        "raw_matching_millimes": matching,
        "voters": len(contributions_millimes),
    }


@mcp.tool()
def estimate_works_cost(category: str, surface_m2: float, governorate: str) -> dict:
    """Coût au m² par catégorie, multiplié par un coefficient régional."""
    return _estimate(category, surface_m2, governorate)


if __name__ == "__main__":
    mcp.run()  # transport stdio
