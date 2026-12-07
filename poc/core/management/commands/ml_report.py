"""python manage.py ml_report

Affiche précision / rappel / F1 de l'IsolationForest et écrit poc/ml_report.json.
"""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from core import ml


class Command(BaseCommand):
    help = "Évalue le modèle de détection d'anomalies (précision, rappel, F1)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--json",
            default=None,
            help="Chemin du rapport JSON (défaut : poc/ml_report.json).",
        )

    def handle(self, *args, **options):
        report = ml.evaluate()
        anomalies = report["per_class"]["anomalie"]
        normal = report["per_class"]["normal"]
        matrix = report["confusion_matrix"]["rows_true_columns_pred"]

        self.stdout.write(
            f"IsolationForest(n_estimators=200, contamination={report['contamination']})\n"
            f"{report['n_samples']} échantillons, {report['n_anomalies']} anomalies réelles\n"
        )
        self.stdout.write("Matrice de confusion (lignes = vérité, colonnes = prédiction)")
        self.stdout.write(f"{'':<14}{'pred normal':>13}{'pred anomalie':>15}")
        self.stdout.write(f"{'true normal':<14}{matrix[0][0]:>13}{matrix[0][1]:>15}")
        self.stdout.write(f"{'true anomalie':<14}{matrix[1][0]:>13}{matrix[1][1]:>15}\n")

        self.stdout.write(f"{'classe':<12}{'précision':>11}{'rappel':>9}{'F1':>8}{'support':>9}")
        for label, row in (("anomalie", anomalies), ("normal", normal)):
            self.stdout.write(
                f"{label:<12}{row['precision']:>11.3f}{row['recall']:>9.3f}"
                f"{row['f1']:>8.3f}{row['support']:>9}"
            )
        self.stdout.write(self.style.SUCCESS(f"\nF1 macro : {report['macro_f1']:.3f}"))

        path = Path(options["json"] or Path(settings.BASE_DIR) / "ml_report.json")
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stdout.write(f"Rapport écrit dans {path}")
