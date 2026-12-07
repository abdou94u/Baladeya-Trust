"""Tests SSE, dashboard et endpoints de vérification."""
import asyncio

from django.test import Client, SimpleTestCase

from core import services
from core.models import LedgerEntry
from core.tests import BaseTestCase, make_municipality, make_project
from realtime.broker import EventBroker


class BrokerTests(SimpleTestCase):
    def test_publish_reaches_subscriber(self):
        broker = EventBroker()

        async def scenario():
            async def first_message():
                async for message in broker.subscribe():
                    return message

            task = asyncio.create_task(first_message())
            await asyncio.sleep(0.01)
            broker.publish("KAS", "vote", {"project": "PROP-0001"})
            return await asyncio.wait_for(task, timeout=2)

        message = asyncio.run(scenario())
        self.assertEqual(message["type"], "vote")
        self.assertEqual(message["municipality"], "KAS")
        self.assertEqual(message["payload"]["project"], "PROP-0001")

    def test_sse_endpoint_headers(self):
        response = Client().get("/api/events/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response["Content-Type"])
        self.assertEqual(response["Cache-Control"], "no-cache")


class DashboardTests(BaseTestCase):
    def test_dashboard_page_loads(self):
        response = Client().get("/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Baladiya-Trust")
        # La page est un shell : le flux SSE est ouvert par /assets/app.js.
        self.assertContains(response, "/assets/app.js")

    def test_dashboard_asset_opens_sse(self):
        response = Client().get("/assets/app.js")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/api/events/")

    def test_root_redirects_to_dashboard(self):
        response = Client().get("/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/dashboard/")

    def test_ledger_verify_endpoint(self):
        anchor = services.anchor({"project": "PROP-0001", "matching_tnd": 12.5})
        response = Client().get("/api/ledger/verify/", {"tx_hash": anchor["tx_hash"]})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["verified"])
        self.assertEqual(response.json()["entry"]["commitment"], anchor["commitment"])

    def test_ledger_verify_unknown_tx(self):
        response = Client().get("/api/ledger/verify/", {"tx_hash": "0xdead"})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.json()["found"])
