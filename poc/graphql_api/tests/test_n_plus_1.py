"""Preuve « pas de N+1 » : le nombre de requêtes SQL ne dépend pas du nombre
de projets demandés, grâce aux DataLoaders.
"""
import json

import strawberry
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from strawberry.extensions import QueryDepthLimiter

from core.models import Anomaly, Contribution, Reading
from core.tests import BaseTestCase, make_citizen, make_municipality, make_project


@strawberry.type
class DeepNode:
    value: int

    @strawberry.field
    def child(self) -> "DeepNode":
        return self


@strawberry.type
class DeepQuery:
    @strawberry.field
    def root(self) -> DeepNode:
        return DeepNode(value=0)

QUERY = """
query Dashboard {
  municipalities {
    code
    name
    projects {
      code
      category
      votes { count totalTnd matchingTnd capped }
      readings(limit: 3) { value metricType }
    }
  }
}
"""


class GraphQLNPlusOneTests(BaseTestCase):
    def _run(self):
        client = Client()
        with CaptureQueriesContext(connection) as captured:
            response = client.post(
                "/graphql/", {"query": QUERY}, content_type="application/json"
            )
        self.assertEqual(response.status_code, 200, response.content)
        payload = json.loads(response.content)
        self.assertNotIn("errors", payload, payload)
        return len(captured.captured_queries), payload

    def test_query_count_is_stable_when_projects_grow(self):
        municipality = make_municipality()
        p1 = make_project(code="PROP-0001", municipality=municipality)
        p2 = make_project(code="PROP-0002", municipality=municipality)
        for project in (p1, p2):
            for value in (10.0, 20.0, 30.0, 40.0):
                Reading.objects.create(
                    project=project,
                    timestamp="2026-01-01T00:00:00Z",
                    metric_type=Reading.Metric.PROGRESS,
                    value=value,
                )
            for i in range(3):
                citizen = make_citizen(f"u-{project.code}-{i}", municipality)
                Contribution.objects.create(
                    project=project,
                    citizen=citizen,
                    amount_tnd=1,
                    nullifier=f"{project.code}-{i}",
                )

        small_count, small_payload = self._run()
        self.assertEqual(len(small_payload["data"]["municipalities"][0]["projects"]), 2)

        # 18 projets de plus : le nombre de requêtes doit rester identique.
        for i in range(3, 21):
            project = make_project(code=f"PROP-{i:04d}", municipality=municipality)
            Reading.objects.create(
                project=project,
                timestamp="2026-01-01T00:00:00Z",
                metric_type=Reading.Metric.PROGRESS,
                value=50.0,
            )
            citizen = make_citizen(f"extra-{i}", municipality)
            Contribution.objects.create(
                project=project,
                citizen=citizen,
                amount_tnd=2,
                nullifier=f"extra-{i}",
            )

        big_count, big_payload = self._run()
        self.assertEqual(len(big_payload["data"]["municipalities"][0]["projects"]), 20)
        self.assertEqual(
            big_count,
            small_count,
            f"N+1 détecté : {small_count} requêtes pour 2 projets, {big_count} pour 20",
        )

    def test_query_depth_is_limited(self):
        # Le schéma réel est naturellement peu profond (municipalité → projets →
        # lectures = 3). On prouve donc le limiteur sur un schéma récursif, et on
        # vérifie que le schéma de production porte bien l'extension.
        limited = strawberry.Schema(
            query=DeepQuery, extensions=[QueryDepthLimiter(max_depth=3)]
        )
        result = limited.execute_sync(
            "{ root { child { child { child { child { value } } } } } }"
        )
        self.assertTrue(result.errors)
        self.assertIn("depth", result.errors[0].message.lower())

        from graphql_api.schema import schema as production_schema

        self.assertTrue(
            any(
                isinstance(extension, QueryDepthLimiter)
                for extension in production_schema.extensions
            )
        )
