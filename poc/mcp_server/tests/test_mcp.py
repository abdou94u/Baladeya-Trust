"""Tests MCP : découverte des 2 outils et des 2 ressources, calcul de coût."""
import asyncio
import json
import unittest

from core.tests import BaseTestCase, make_municipality

from mcp_server import baladiya_treasury_mcp as srv


class McpServerTests(BaseTestCase):
    def test_mcp_tool_is_discoverable(self):
        tools = asyncio.run(srv.mcp.list_tools())
        names = {tool.name for tool in tools}
        self.assertIn("compute_quadratic_matching", names)
        self.assertIn("estimate_works_cost", names)

    def test_mcp_resources_registered(self):
        templates = asyncio.run(srv.mcp.list_resource_templates())
        self.assertEqual(len(templates), 2)

    def test_estimate_works_cost_known_value(self):
        result = srv.estimate_works_cost("voirie", 100, "Kasserine")
        self.assertEqual(result["estimated_cost_tnd"], 19800.0)

    def test_compute_quadratic_matching_known_example(self):
        result = srv.compute_quadratic_matching([1, 1, 1], 1000, 1000)
        self.assertEqual(result["matching_millimes"], 5649)
        self.assertFalse(result["capped"])

    def test_qf_is_capped_at_envelope(self):
        result = srv.compute_quadratic_matching([40] * 35, 1_000_000, 10_000)
        self.assertTrue(result["capped"])
        self.assertEqual(result["matching_millimes"], 10_000_000)

    def test_budget_envelope_resource(self):
        make_municipality(code="KAS", budget=4_200_000)
        payload = json.loads(srv.budget_envelope("KAS"))
        self.assertEqual(payload["annual_tnd"], 4_200_000.0)
        self.assertIn("available_tnd", payload)

    def test_qf_rules_resource(self):
        make_municipality(code="KAS", budget=4_200_000)
        payload = json.loads(srv.qf_rules("KAS"))
        self.assertEqual(payload["matching_ratio"], 0.15)
        self.assertEqual(payload["total_matching_budget_tnd"], 210_000.0)
