"""Tests des 3 skills (2 assertions minimum par skill, comme le guide)."""
from django.test import SimpleTestCase

from blockchain.zk import merkle
from skills.darja_clusterer import DarjaProposalClustererSkill
from skills.quadratic_funding import QuadraticFundingMathSkill
from skills.zk_residency_voter import ZKSoulboundResidencyVoterSkill


class DarjaClustererTests(SimpleTestCase):
    def setUp(self):
        self.skill = DarjaProposalClustererSkill()
        self.first = "n7ebbou tari9 fikrina"

    def test_clusterer_groups_darja_variants(self):
        second = "n7eb trik fi kasserine"
        result = self.skill.run(second, "KAS", known=[("CL-1", self.first)])
        self.assertEqual(result["cluster_id"], "CL-1")
        self.assertTrue(result["is_duplicate"])

        unrelated = self.skill.run("n7eb nchri laptop jdid", "KAS", known=[("CL-1", self.first)])
        self.assertNotEqual(unrelated["cluster_id"], "CL-1")
        self.assertFalse(unrelated["is_duplicate"])

    def test_clusterer_detects_category(self):
        self.assertEqual(self.skill.run("tari9 mhabel", "KAS")["category"], "voirie")
        self.assertEqual(self.skill.run("el madrasa taa el sghar", "KAS")["category"], "ecole")
        self.assertEqual(self.skill.run("el dhaw ma famech", "KAS")["category"], "eclairage")
        self.assertEqual(self.skill.run("el zbel tfih", "KAS")["category"], "dechets")


class QuadraticFundingSkillTests(SimpleTestCase):
    def setUp(self):
        self.skill = QuadraticFundingMathSkill()

    def test_qf_matches_known_example(self):
        many = self.skill.run({"a": 1, "b": 1, "c": 1}, 1000)
        self.assertEqual(many["matching_millimes"], 5649)
        one = self.skill.run({"a": 3}, 1000)
        self.assertEqual(one["matching_millimes"], 0)

    def test_qf_caps_at_envelope(self):
        result = self.skill.run({str(i): 40 for i in range(35)}, 10_000)
        self.assertTrue(result["capped"])
        self.assertEqual(result["matching_millimes"], 10_000_000)


class ZKResidencySkillTests(SimpleTestCase):
    def setUp(self):
        self.skill = ZKSoulboundResidencyVoterSkill()
        self.secrets = [f"secret-{i}" for i in range(8)]
        self.levels = merkle.build_tree(
            [merkle.leaf(s, "KAS", merkle.citizen_salt(s)) for s in self.secrets]
        )

    def test_zk_member_proof_valid(self):
        result = self.skill.run("secret-3", "KAS", 1, self.levels)
        self.assertTrue(result["residency_ok"])
        self.assertTrue(result["root"].startswith("0x"))
        self.assertGreater(len(result["proof"]), 0)

        outsider = self.skill.run("not-a-member", "KAS", 1, self.levels)
        self.assertFalse(outsider["residency_ok"])

    def test_nullifier_reuse_flags_second_vote(self):
        first = self.skill.run("secret-3", "KAS", 1, self.levels)
        second = self.skill.run(
            "secret-3", "KAS", 1, self.levels, used_nullifiers=[first["nullifier"]]
        )
        self.assertTrue(second["nullifier_used"])
        self.assertEqual(first["nullifier"], second["nullifier"])
