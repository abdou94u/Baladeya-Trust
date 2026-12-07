"""Skill de financement quadratique : tout en millimes entiers."""
from core.services import qf_matching_millimes

from .base import BaseAgentSkill


class QuadraticFundingMathSkill(BaseAgentSkill):
    name = "quadratic_funding"

    def run(self, contributions, envelope):
        """contributions : {votant: TND} ; envelope : TND."""
        contributions_millimes = [int(round(value * 1000)) for value in contributions.values()]
        envelope_millimes = int(round(envelope * 1000))
        raw, _ = qf_matching_millimes(contributions_millimes, 10**18)
        matching = min(raw, envelope_millimes)
        return {
            "raw_millimes": raw,
            "matching_millimes": matching,
            "envelope_millimes": envelope_millimes,
            "capped": raw > envelope_millimes,
            "total_millimes": sum(contributions_millimes),
            "voters": len(contributions_millimes),
        }
