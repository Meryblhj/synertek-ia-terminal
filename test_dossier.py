"""
Script de test rapide pour le générateur de dossiers Word.
Utilise uniquement les données mock, sans LLM ni graphiques.

Usage:
    python test_dossier.py
"""
from datetime import date
from pathlib import Path

from domain.models.vessel_data import VesselData
from domain.models.kpi_result import KPIResult
from application.analytics.cadence_analyzer import CadenceAnalyzer
from application.automation.dossier_generator import DossierGenerator


def main():
    print("=" * 60)
    print("  Test du générateur de dossiers Word")
    print("=" * 60)

    # 1. Créer les données mock
    analyzer = CadenceAnalyzer()
    vessels = analyzer.create_mock_data()
    print(f"\n✅ {len(vessels)} navire(s) mock créé(s)")

    # 2. Calculer les KPIs
    kpis = analyzer.analyze_fleet(vessels)
    print(f"✅ KPIs calculés pour {len(kpis)} navire(s)")

    # Afficher un résumé
    for kpi in kpis:
        print(f"   • {kpi.vessel_name}: cadence={kpi.discharge_cadence:,.1f} t/j, "
              f"efficacité={kpi.efficiency_ratio:.1%}")

    # 3. Générer les dossiers Word
    output_dir = Path("output/dossiers")
    generator = DossierGenerator(output_dir=output_dir)

    print(f"\n📄 Génération des dossiers dans: {output_dir.resolve()}")

    # Dossier individuel pour chaque navire
    for vessel, kpi in zip(vessels, kpis):
        path = generator.generate_vessel_dossier(vessel=vessel, kpi=kpi)
        print(f"   ✅ {path.name}")

    # Rapport de flotte consolidé
    fleet_path = generator.generate_fleet_report(vessels=vessels, kpis=kpis)
    print(f"   ✅ {fleet_path.name}")

    print(f"\n{'=' * 60}")
    print(f"  Terminé ! {len(vessels) + 1} document(s) Word généré(s)")
    print(f"  Ouvrir le dossier: {output_dir.resolve()}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
