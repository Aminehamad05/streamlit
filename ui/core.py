"""Logique pure de l'interface (sans Streamlit) : lecture des resultats et tableaux derives.

Aucune fonction de ce module n'appelle le solveur : elles ne font que relire le
dictionnaire `results` decrit page 7 du guide.
"""

from __future__ import annotations

import json

import pandas as pd

# (cle results, cle table, libelle affiche)
STEPS = (
    ("selection", "maintenance", "PLNE · maintenance"),
    ("scheduling", "schedule", "PLM · activation"),
    ("allocation", "allocations", "PL · répartition"),
)
STEP_LABELS = {key: label for key, _, label in STEPS}
TABLE_BY_STEP = {key: table for key, table, _ in STEPS}

STATUS_LABELS = {
    "optimal": "optimal",
    "infeasible": "infaisable",
    "not_optimal": "optimalité non démontrée",
    "error": "erreur",
}

METRICS = (
    ("Score PLNE", "selection", "objective_value"),
    ("Énergie (kWh)", "scheduling", "total_energy_kwh"),
    ("Coût (DT)", "scheduling", "total_electricity_cost_dt"),
    ("Score PL", "allocation", "objective_value"),
)


def fingerprint(data) -> str:
    """Empreinte stable des donnees, pour detecter un resultat perime."""
    return json.dumps(data, sort_keys=True, ensure_ascii=False)


def fmt(value, digits: int = 4) -> str:
    """Affichage sans arrondi inutile ; conserve les valeurs fractionnaires."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "oui" if value else "non"
    if isinstance(value, int):
        return str(value)
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number == int(number):
        return str(int(number))
    return f"{number:.{digits}f}".rstrip("0").rstrip(".")


def step_status(results, key: str):
    step = (results or {}).get(key)
    if step is None:
        return None
    return step.get("status")


def step_message(results, key: str) -> str:
    step = (results or {}).get(key)
    if step is None:
        return ""
    return step.get("message") or ""


def status_label(status) -> str:
    if status is None:
        return "non exécutée"
    return STATUS_LABELS.get(status, str(status))


def first_blocking(results):
    """Premiere etape non optimale : (cle, statut). (None, None) si tout est optimal."""
    for key, _, _ in STEPS:
        status = step_status(results, key)
        if status != "optimal":
            return key, status
    return None, None


def all_optimal(results) -> bool:
    return first_blocking(results)[0] is None


def is_partial(results) -> bool:
    return not all_optimal(results)


def is_license_error(results) -> bool:
    text = " ".join(step_message(results, k) for k, _, _ in STEPS).lower()
    return "licen" in text


def _table(results, key: str):
    step = (results or {}).get(key)
    if not step or step.get("status") != "optimal":
        return []
    return step.get(TABLE_BY_STEP[key]) or []


def maintenance_grid(data, results) -> pd.DataFrame:
    """Grille serveur x periode. La maintenance prime sur l'etat allume/eteint."""
    servers = [row["server_id"] for row in data.get("servers", [])]
    periods = [row["period_id"] for row in data.get("periods", [])]

    maintenance = {
        (row["server_id"], row["period_id"]): row["in_maintenance"]
        for row in _table(results, "selection")
    }
    schedule = {
        (row["server_id"], row["period_id"]): row for row in _table(results, "scheduling")
    }

    rows = []
    for server_id in servers:
        row = {"Serveur": server_id}
        for period_id in periods:
            if maintenance.get((server_id, period_id)) == 1:
                row[period_id] = "En maintenance"
            elif schedule:
                item = schedule.get((server_id, period_id))
                if item is None:
                    row[period_id] = "—"
                elif item.get("active"):
                    row[period_id] = f"Allumé · {fmt(item['provisioned_cpu'])} cœurs"
                else:
                    row[period_id] = "Éteint"
            else:
                row[period_id] = "Disponible"
        rows.append(row)
    return pd.DataFrame(rows)


def period_frame(data, results) -> pd.DataFrame:
    """CPU prevu par serveur et par periode, avec les totaux energetiques."""
    servers = [row["server_id"] for row in data.get("servers", [])]
    periods = [row["period_id"] for row in data.get("periods", [])]
    schedule = {
        (row["server_id"], row["period_id"]): row for row in _table(results, "scheduling")
    }
    if not schedule:
        return pd.DataFrame()

    rows = []
    for period_id in periods:
        row = {"Période": period_id}
        power = energy = cost = 0.0
        for server_id in servers:
            item = schedule.get((server_id, period_id), {})
            row[server_id] = fmt(item.get("provisioned_cpu", 0))
            power += float(item.get("power_w") or 0)
            energy += float(item.get("energy_kwh") or 0)
            cost += float(item.get("electricity_cost_dt") or 0)
        row["Puissance (W)"] = fmt(power)
        row["Énergie (kWh)"] = fmt(energy)
        row["Coût (DT)"] = fmt(cost)
        rows.append(row)

    step = results["scheduling"]
    total = {"Période": "Total"}
    total.update({server_id: "" for server_id in servers})
    total["Puissance (W)"] = ""
    total["Énergie (kWh)"] = fmt(step.get("total_energy_kwh"))
    total["Coût (DT)"] = fmt(step.get("total_electricity_cost_dt"))
    rows.append(total)
    return pd.DataFrame(rows)


def _demand(data) -> dict:
    return {
        (row["workload_id"], row["period_id"]): row["cpu_demand"]
        for row in data.get("workloads", [])
    }


def allocation_frame(data, results) -> pd.DataFrame:
    """Cœurs attribues par tache, serveur et periode."""
    servers = [row["server_id"] for row in data.get("servers", [])]
    periods = [row["period_id"] for row in data.get("periods", [])]
    workloads = sorted({row["workload_id"] for row in data.get("workloads", [])})
    allocations = {
        (row["server_id"], row["workload_id"], row["period_id"]): row["allocated_cpu"]
        for row in _table(results, "allocation")
    }
    demand = _demand(data)

    rows = []
    for period_id in periods:
        for workload_id in workloads:
            if not allocations:
                continue
            row = {"Période": period_id, "Charge": workload_id}
            total = 0.0
            for server_id in servers:
                value = float(allocations.get((server_id, workload_id, period_id), 0))
                row[server_id] = fmt(value)
                total += value
            asked = float(demand.get((workload_id, period_id), 0))
            row["Alloué"] = fmt(total)
            row["Demandé"] = fmt(asked)
            row["Écart"] = fmt(total - asked)
            row["Couverture"] = "100 %" if asked == 0 or abs(total - asked) < 1e-9 else f"{100 * total / asked:.1f} %"
            rows.append(row)
    return pd.DataFrame(rows)


def coverage_frame(data, results) -> pd.DataFrame:
    """Cœurs alloues compares a la demande de chaque charge et periode."""
    allocations = _table(results, "allocation")
    demand = _demand(data)
    if not allocations:
        return pd.DataFrame()

    rows = []
    periods = [row["period_id"] for row in data.get("periods", [])]
    workloads = sorted({row["workload_id"] for row in data.get("workloads", [])})
    for period_id in periods:
        for workload_id in workloads:
            asked = float(demand.get((workload_id, period_id), 0))
            given = sum(
                float(row["allocated_cpu"])
                for row in allocations
                if row["workload_id"] == workload_id and row["period_id"] == period_id
            )
            rows.append(
                {
                    "Période": period_id,
                    "Charge": workload_id,
                    "Demandé": round(asked, 6),
                    "Alloué": round(given, 6),
                }
            )
    return pd.DataFrame(rows)


def utilisation_frame(data, results) -> pd.DataFrame:
    """CPU prevu / capacite disponible de chaque periode."""
    capacity = {row["period_id"]: 0.0 for row in data.get("periods", [])}
    maintenance = {
        (row["server_id"], row["period_id"]): row["in_maintenance"]
        for row in _table(results, "selection")
    }
    for server in data.get("servers", []):
        for period in data.get("periods", []):
            available = 1 - maintenance.get((server["server_id"], period["period_id"]), 0)
            capacity[period["period_id"]] += float(server["cpu_capacity"]) * available

    provisioned = {period_id: 0.0 for period_id in capacity}
    for row in _table(results, "scheduling"):
        provisioned[row["period_id"]] += float(row["provisioned_cpu"])

    rows = []
    for period in data.get("periods", []):
        period_id = period["period_id"]
        total = provisioned.get(period_id, 0.0)
        available = capacity.get(period_id, 0.0)
        rows.append(
            {
                "Période": period_id,
                "Capacité disponible": fmt(available),
                "CPU prévu": fmt(total),
                "Utilisation": "sans objet" if available == 0 else f"{100 * total / available:.1f} %",
            }
        )
    return pd.DataFrame(rows)


def power_frame(data, results) -> pd.DataFrame:
    """Puissance en W par serveur et periode (pour le graphique)."""
    servers = [row["server_id"] for row in data.get("servers", [])]
    periods = [row["period_id"] for row in data.get("periods", [])]
    schedule = {
        (row["server_id"], row["period_id"]): row for row in _table(results, "scheduling")
    }
    rows = []
    for period_id in periods:
        row = {"Période": period_id}
        for server_id in servers:
            row[server_id] = float(schedule.get((server_id, period_id), {}).get("power_w") or 0)
        rows.append(row)
    return pd.DataFrame(rows)


def metric_value(results, step_key: str, field: str):
    step = (results or {}).get(step_key)
    if not step or step.get("status") != "optimal":
        return None
    return step.get(field)


def comparison_frame(reference, variant) -> pd.DataFrame:
    """Ecarts variante - reference. Denominateur nul -> « sans objet »."""
    rows = []
    for label, step_key, field in METRICS:
        ref_value = metric_value(reference, step_key, field)
        var_value = metric_value(variant, step_key, field)
        if ref_value is None or var_value is None:
            continue
        delta = var_value - ref_value
        relative = "sans objet" if ref_value == 0 else f"{100 * delta / ref_value:.2f} %"
        rows.append(
            {
                "Indicateur": label,
                "Référence": fmt(ref_value),
                "Variante": fmt(var_value),
                "Écart": f"{delta:+.{4}f}".rstrip("0").rstrip("."),
                "Écart relatif": relative,
            }
        )
    return pd.DataFrame(rows)


def status_frame(reference, variant) -> pd.DataFrame:
    rows = []
    for key, _, label in STEPS:
        rows.append(
            {
                "Étape": label,
                "Référence": status_label(step_status(reference, key)),
                "Variante": status_label(step_status(variant, key)),
            }
        )
    return pd.DataFrame(rows)


def export_name(kind: str, results, simulation: bool) -> str:
    """Nom du fichier telecharge, prefixe en mode simulation et si export partiel."""
    prefix = ""
    if simulation:
        prefix += "SIMULATION_"
    if is_partial(results):
        prefix += "PARTIEL_"
    return f"{prefix}resultats_{kind}.zip"
