"""python manage.py llm_check

Vérifie qu'Ollama répond et que la catégorisation fonctionne.
À lancer la veille de la démonstration.
"""
from django.core.management.base import BaseCommand

from core import llm

SAMPLES = [
    "tari9 el madrasa mhabel barsha",
    "el dhou ma ych3alch fel zenqa",
    "famma fuite fel ma",
    "el classe taa el sghar mhabel",
]


class Command(BaseCommand):
    help = "Teste le LLM local (Ollama) et la catégorisation d'intention."

    def handle(self, *args, **options):
        status = llm.status()
        self.stdout.write(
            f"LLM activé : {status['enabled']}\n"
            f"Ollama joignable : {status['reachable']}\n"
            f"Hôte : {status['host']}\n"
            f"Modèle : {status['model']}\n"
        )

        if not status["reachable"]:
            self.stdout.write(
                self.style.WARNING(
                    "Ollama ne répond pas -> le PoC utilise les règles déterministes.\n"
                    "Pour activer le LLM : ollama serve   puis   ollama pull qwen2.5:1.5b"
                )
            )
            return

        warm = llm.warmup()
        self.stdout.write(f"Chargement du modèle : {warm['seconds']} s (ok={warm['ok']})\n")

        for text in SAMPLES:
            result = llm.classify(text)
            label = f"{result['category']} (llm)" if result else "echec -> regles"
            self.stdout.write(f"  {text:<38} {label}")

        example = llm.explain({"decision": "retard de 24 %", "projet": "PROP-1002"})
        self.stdout.write(f"\nExemple d'explication : {example or '(non disponible)'}")
        self.stdout.write(self.style.SUCCESS("\nLLM prêt pour la démonstration."))
