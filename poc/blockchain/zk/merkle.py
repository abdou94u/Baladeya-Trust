"""Arbre de Merkle de résidence — même règle de hachage que le vérificateur
Solidity : keccak256, paires triées.

Un citoyen prouve « je suis dans l'arbre de ma municipalité » sans révéler son
secret. Le nullifier empêche de voter deux fois pour le même projet.
"""
from eth_utils import keccak


def citizen_salt(secret: str) -> str:
    return keccak(text="salt|" + secret).hex()[:16]


def leaf(secret: str, municipality_code: str, salt: str) -> bytes:
    return keccak(text=f"{secret}|{municipality_code}|{salt}")


def nullifier(secret: str, proposal_id, election_id: str) -> bytes:
    return keccak(text=f"{secret}|{proposal_id}|{election_id}")


def spend_commitment(proposal_id, total, matching, salt: str) -> bytes:
    return keccak(text=f"{proposal_id}|{total}|{matching}|{salt}")


def _pair(a: bytes, b: bytes) -> bytes:
    return keccak(a + b) if a <= b else keccak(b + a)


def build_tree(leaves: list[bytes]) -> list[list[bytes]]:
    level = sorted(leaves)
    levels = [level]
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            a = level[i]
            b = level[i + 1] if i + 1 < len(level) else level[i]
            nxt.append(_pair(a, b))
        level = nxt
        levels.append(level)
    return levels


def root(levels: list[list[bytes]]) -> bytes:
    return levels[-1][0] if levels and levels[-1] else b"\x00" * 32


def proof(levels: list[list[bytes]], lf: bytes) -> list[bytes]:
    idx = levels[0].index(lf)  # ValueError si la feuille n'est pas membre
    path = []
    for level in levels[:-1]:
        sibling = idx ^ 1
        path.append(level[sibling] if sibling < len(level) else level[idx])
        idx //= 2
    return path


def verify(lf: bytes, path: list[bytes], rt: bytes) -> bool:
    h = lf
    for p in path:
        h = _pair(h, p)
    return h == rt
