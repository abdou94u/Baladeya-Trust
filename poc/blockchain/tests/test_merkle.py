"""Tests de l'arbre de Merkle (1 000 feuilles, preuve, altération)."""
from django.test import SimpleTestCase

from blockchain.zk import merkle as m


class MerkleTests(SimpleTestCase):
    def setUp(self):
        self.leaves = [m.leaf(f"secret-{i}", "KAS", m.citizen_salt(f"secret-{i}")) for i in range(1000)]
        self.levels = m.build_tree(self.leaves)
        self.root = m.root(self.levels)

    def test_member_proofs_verify(self):
        for index in (0, 1, 17, 500, 999):
            leaf = self.leaves[index]
            path = m.proof(self.levels, leaf)
            self.assertTrue(m.verify(leaf, path, self.root))

    def test_non_member_fails(self):
        outsider = m.leaf("not-in-the-tree", "KAS", m.citizen_salt("not-in-the-tree"))
        with self.assertRaises(ValueError):
            m.proof(self.levels, outsider)
        self.assertFalse(m.verify(outsider, [], self.root))

    def test_tampered_proof_fails(self):
        leaf = self.leaves[42]
        path = m.proof(self.levels, leaf)
        path[0] = bytes([path[0][0] ^ 0xFF]) + path[0][1:]
        self.assertFalse(m.verify(leaf, path, self.root))

    def test_tree_is_deterministic(self):
        again = m.build_tree(list(reversed(self.leaves)))
        self.assertEqual(m.root(again), self.root)
