"""python manage.py simulate --project PROP-0003 --progress 6 --disbursed 30

Injecte un relevé d'avancement et lance la détection (rôle du simulateur gRPC).
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from core import services
from core.models import Project, Reading


class Command(BaseCommand):
    help = "Ajoute un relevé d'avancement et détecte une éventuelle anomalie."

    def add_arguments(self, parser):
        parser.add_argument("--project", required=True)
        parser.add_argument("--progress", type=float, required=True)
        parser.add_argument("--disbursed", type=float, default=None)

    def handle(self, *args, **options):
        project = Project.objects.get(code=options["project"])
        if options["disbursed"] is not None:
            project.disbursed_pct = options["disbursed"]
            project.save(update_fields=["disbursed_pct"])

        Reading.objects.create(
            project=project,
            timestamp=timezone.now(),
            metric_type=Reading.Metric.PROGRESS,
            value=options["progress"],
        )
        result = services.detect_and_record(project)

        self.stdout.write(
            self.style.SUCCESS(
                f"{result['project']} : avancement {result['progress_pct']}% / "
                f"decaisse {result['disbursed_pct']}% -> retard {result['lag_pct']}% "
                f"| z={result['z_score']} | anomalie={result['is_anomaly']} "
                f"({result['severity']})"
            )
        )
