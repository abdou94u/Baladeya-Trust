"""Preuve de résidence ZK-style : appartenance Merkle + nullifier anti-rejeu."""
from blockchain.zk import merkle as m

from .base import BaseAgentSkill


class ZKSoulboundResidencyVoterSkill(BaseAgentSkill):
    name = "zk_residency_voter"

    def run(
        self,
        citizen_secret,
        municipality,
        proposal_id,
        levels,
        election_id="ELEC-2026",
        used_nullifiers=(),
    ):
        lf = m.leaf(citizen_secret, municipality, m.citizen_salt(citizen_secret))
        nul = "0x" + m.nullifier(citizen_secret, proposal_id, election_id).hex()
        try:
            path = m.proof(levels, lf)
        except ValueError:
            return {
                "residency_ok": False,
                "nullifier": nul,
                "nullifier_used": nul in used_nullifiers,
            }
        return {
            "residency_ok": m.verify(lf, path, m.root(levels)),
            "leaf": "0x" + lf.hex(),
            "proof": ["0x" + p.hex() for p in path],
            "root": "0x" + m.root(levels).hex(),
            "nullifier": nul,
            "nullifier_used": nul in used_nullifiers,
        }
