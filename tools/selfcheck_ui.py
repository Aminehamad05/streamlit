"""Auto-controle de la couche de lecture de l'interface, sur les trois cas de demo.

Aucun solveur n'est appele : on relit seulement les sorties du simulateur avec
les fonctions de `ui/core.py` (les memes que celles utilisees par les ecrans).

    python tools/selfcheck_ui.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import demo_ro  # noqa: E402

from ui import core  # noqa: E402

REFERENCE_VALUES = {"energy": 0.746, "cost": 0.2238, "selection": 14, "allocation": 19}


def case(demand: float) -> dict:
    data = demo_ro.apply_scenario(demo_ro.base, {})
    next(
        row
        for row in data["workloads"]
        if (row["workload_id"], row["period_id"]) == ("W1", "T3")
    )["cpu_demand"] = demand
    return data


def total_row(frame):
    return frame.iloc[-1]


def check_reference(data, results) -> None:
    assert core.all_optimal(results), results
    grid = core.maintenance_grid(data, results)
    assert grid.loc[grid["Serveur"] == "S1", "T3"].item() == "En maintenance"
    assert grid.loc[grid["Serveur"] == "S2", "T3"].item().startswith("Allumé")

    periods = core.period_frame(data, results)
    assert total_row(periods)["Énergie (kWh)"] == "0.746", periods
    assert total_row(periods)["Coût (DT)"] == "0.2238", periods

    allocations = core.allocation_frame(data, results)
    assert len(allocations) == 8, allocations
    assert allocations.set_index(["Période", "Charge"]).loc[("T3", "W1"), "Alloué"] == "5"

    utilisation = core.utilisation_frame(data, results)
    assert utilisation.set_index("Période").loc["T3", "Utilisation"] == "50.0 %", utilisation

    selection = results["selection"]
    assert selection["objective_value"] == REFERENCE_VALUES["selection"]
    assert results["allocation"]["objective_value"] == REFERENCE_VALUES["allocation"]

    assert core.export_name("reference", results, True) == "SIMULATION_resultats_reference.zip"
    print("cas 5  · référence  OK  (0.746 kWh, 0.2238 DT, 12/12/24 lignes)")


def check_variant(data, results, reference_results) -> None:
    assert core.all_optimal(results), results
    deltas = core.comparison_frame(reference_results, results).set_index("Indicateur")
    assert deltas.loc["Énergie (kWh)", "Écart"] == "+0.138", deltas
    assert deltas.loc["Coût (DT)", "Écart"] == "+0.0414", deltas
    statuses = core.status_frame(reference_results, results)
    assert set(statuses["Variante"]) == {"optimal"}
    print("cas 9  · variante   OK  (+0.138 kWh, +0.0414 DT)")


def check_infeasible(data, results) -> None:
    key, status = core.first_blocking(results)
    assert (key, status) == ("selection", "infeasible"), results
    assert results["scheduling"] is None and results["allocation"] is None
    assert core.is_partial(results)
    assert core.export_name("variante", results, True) == "SIMULATION_PARTIEL_resultats_variante.zip"
    assert core.maintenance_grid(data, results).shape[0] == 3
    print("cas 22 · infaisable OK  (PLNE infaisable, étapes suivantes à null)")


def main() -> int:
    reference_data = case(5)
    reference_results = demo_ro.run_pipeline(reference_data)
    check_reference(reference_data, reference_results)

    check_variant(case(9), demo_ro.run_pipeline(case(9)), reference_results)
    check_infeasible(case(22), demo_ro.run_pipeline(case(22)))

    # Garde-fou : la reference d'origine n'a pas bouge.
    assert demo_ro.base["workloads"][4]["cpu_demand"] == 5
    print("reference intacte OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
