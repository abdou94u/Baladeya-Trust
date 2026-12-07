"""Construit l'arbre global des citoyens à partir de la base.

Le code de municipalité est dans chaque feuille : une preuve de Kasserine ne
peut pas être rejouée pour une autre ville.
"""
from core.models import Citizen

from .zk import merkle as m


def citizen_leaf(secret: str, municipality_code: str) -> bytes:
    return m.leaf(secret, municipality_code, m.citizen_salt(secret))


def build_registry() -> list[list[bytes]]:
    rows = Citizen.objects.exclude(secret="").values_list("secret", "municipality__code")
    return m.build_tree([citizen_leaf(secret, code) for secret, code in rows])


def registry_root_hex() -> str:
    return "0x" + m.root(build_registry()).hex()


def proof_for(secret: str, municipality_code: str) -> dict:
    levels = build_registry()
    lf = citizen_leaf(secret, municipality_code)
    try:
        path = m.proof(levels, lf)
    except ValueError:
        return {"member": False, "leaf": "0x" + lf.hex(), "root": registry_root_hex()}
    return {
        "member": m.verify(lf, path, m.root(levels)),
        "leaf": "0x" + lf.hex(),
        "proof": ["0x" + p.hex() for p in path],
        "root": registry_root_hex(),
    }
