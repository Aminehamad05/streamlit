"""Écran 1 · Mes besoins — import JSON/CSV, saisie manuelle et validation."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from . import common, core, state

KIT_DATA = Path(__file__).resolve().parent.parent / "data"

SERVERS_COLUMNS = ["server_id", "cpu_capacity", "idle_power_w", "max_power_w", "maintenance_periods"]
PERIODS_COLUMNS = ["period_id", "electricity_price_dt_kwh", "max_parallel_maintenance"]
WORKLOADS_COLUMNS = ["workload_id", "period_id", "cpu_demand"]
PREFERENCES_COLUMNS = ["server_id", "workload_id", "penalty"]

CSV_FILES = ("servers.csv", "periods.csv", "workloads.csv", "allocation_preferences.csv")


def _empty(columns) -> pd.DataFrame:
    frame = pd.DataFrame({name: pd.Series(dtype="str" if name.endswith("_id") else "float") for name in columns})
    return frame


def _frame(rows, columns) -> pd.DataFrame:
    if not rows:
        return _empty(columns)
    return pd.DataFrame([{name: row.get(name) for name in columns} for row in rows])


def _records(frame: pd.DataFrame, id_columns) -> list[dict]:
    """Convertit un data_editor en lignes Python propres (ids en texte, nombres en float)."""
    frame = frame.dropna(how="all")
    records = []
    for _, row in frame.iterrows():
        record = {}
        missing_id = False
        for column in frame.columns:
            value = row[column]
            if column in id_columns:
                if pd.isna(value):
                    missing_id = True
                    break
                record[column] = str(value).strip()
            else:
                record[column] = 0.0 if pd.isna(value) else float(value)
        if not missing_id:
            records.append(record)
    return records


def _manual_seed() -> dict:
    return st.session_state.get("manual_seed") or {}


def _load_kit_example():
    path = KIT_DATA / "exemple_commun.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _banner() -> None:
    common.simulation_banner()


def _import_json() -> None:
    st.caption("Un seul fichier contenant les quatre tables et `period_duration_hours`.")
    uploaded = st.file_uploader("Fichier JSON", type=["json"], key="json_upload")
    if st.button("Charger et valider le JSON", disabled=uploaded is None, key="json_load"):
        try:
            data = st.session_state.backend.load_json(uploaded.getvalue())
        except ValueError as exc:
            st.error(f"Import refusé — {exc}")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Import impossible — {exc}")
        else:
            state.set_reference(data, "JSON")
            st.success("Données importées et validées. Les résultats précédents sont effacés.")


def _import_csv() -> None:
    st.caption("Fournir les quatre CSV et la durée commune lue dans `settings.json` ou saisie ici.")
    contents = {}
    columns = st.columns(2)
    for index, name in enumerate(CSV_FILES):
        with columns[index % 2]:
            upload = st.file_uploader(name, type=["csv"], key=f"csv_{name}")
            if upload is not None:
                contents[name] = upload.getvalue()
    hours = st.number_input(
        "Durée d'une période (h)",
        min_value=0.0001,
        value=1.0,
        step=0.5,
        format="%.4g",
        key="csv_duration",
    )
    ready = len(contents) == len(CSV_FILES)
    if st.button("Charger et valider les CSV", disabled=not ready, key="csv_load"):
        try:
            data = st.session_state.backend.load_csv(contents, hours)
        except ValueError as exc:
            st.error(f"Import refusé — {exc}")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Import impossible — {exc}")
        else:
            state.set_reference(data, "CSV")
            st.success("Les quatre CSV produisent les mêmes données que le JSON de référence.")


def _manual_editors() -> None:
    seed = _manual_seed()
    epoch = st.session_state.get("manual_epoch", 0)

    example = _load_kit_example()
    if example is not None and st.button("Charger l'exemple de référence dans l'éditeur", key="seed_example"):
        st.session_state.manual_seed = example
        st.session_state.manual_epoch = epoch + 1
        st.rerun()

    st.caption("Saisie libre : chaque ligne est un dictionnaire ; les identifiants restent du texte.")

    servers = st.data_editor(
        _frame(seed.get("servers"), SERVERS_COLUMNS),
        num_rows="dynamic",
        key=f"ed_servers_{epoch}",
        column_config={
            "server_id": "Serveur",
            "cpu_capacity": st.column_config.NumberColumn("Cœurs", min_value=0.0, step=1.0, format="%.4g"),
            "idle_power_w": st.column_config.NumberColumn("Repos (W)", min_value=0.0, step=1.0, format="%.4g"),
            "max_power_w": st.column_config.NumberColumn("Maximum (W)", min_value=0.0, step=1.0, format="%.4g"),
            "maintenance_periods": st.column_config.NumberColumn("Maintenance", min_value=0.0, step=1.0, format="%.4g"),
        },
    )

    periods = st.data_editor(
        _frame(seed.get("periods"), PERIODS_COLUMNS),
        num_rows="dynamic",
        key=f"ed_periods_{epoch}",
        column_config={
            "period_id": "Période",
            "electricity_price_dt_kwh": st.column_config.NumberColumn("DT/kWh", min_value=0.0, step=0.01, format="%.4g"),
            "max_parallel_maintenance": st.column_config.NumberColumn("Maintenance max", min_value=0.0, step=1.0, format="%.4g"),
        },
    )

    workloads = st.data_editor(
        _frame(seed.get("workloads"), WORKLOADS_COLUMNS),
        num_rows="dynamic",
        key=f"ed_workloads_{epoch}",
        column_config={
            "workload_id": "Charge",
            "period_id": "Période",
            "cpu_demand": st.column_config.NumberColumn("Cœurs demandés", min_value=0.0, step=1.0, format="%.4g"),
        },
    )

    preferences = st.data_editor(
        _frame(seed.get("allocation_preferences"), PREFERENCES_COLUMNS),
        num_rows="dynamic",
        key=f"ed_prefs_{epoch}",
        column_config={
            "server_id": "Serveur",
            "workload_id": "Charge",
            "penalty": st.column_config.NumberColumn("Pénalité", min_value=0.0, step=1.0, format="%.4g"),
        },
    )

    hours = st.number_input(
        "Durée d'une période (h)",
        min_value=0.0001,
        value=float(seed.get("period_duration_hours", 1.0)),
        step=0.5,
        format="%.4g",
        key=f"manual_duration_{epoch}",
    )

    if st.button("Valider la saisie", type="primary", key="manual_validate"):
        data = {
            "period_duration_hours": hours,
            "servers": _records(servers, {"server_id"}),
            "periods": _records(periods, {"period_id"}),
            "workloads": _records(workloads, {"workload_id", "period_id"}),
            "allocation_preferences": _records(preferences, {"server_id", "workload_id"}),
        }
        found = state.errors(data)
        if found:
            st.error("Saisie refusée :\n\n- " + "\n- ".join(str(item) for item in found))
        else:
            state.set_reference(data, "saisie manuelle")
            st.success("Saisie valide : elle devient la référence et efface la variante.")


def _preview(data, origin: str) -> None:
    st.subheader("Données actives")
    st.caption(f"Source : {origin} · durée d'une période : {core.fmt(data.get('period_duration_hours'))} h")

    found = state.errors(data)
    if found:
        st.error("Contrôles en échec :\n\n- " + "\n- ".join(str(item) for item in found))
    else:
        st.success("Toutes les tables respectent le dictionnaire des entrées.")

    tables = (
        ("Serveurs", data.get("servers"), SERVERS_COLUMNS),
        ("Périodes", data.get("periods"), PERIODS_COLUMNS),
        ("Charges", data.get("workloads"), WORKLOADS_COLUMNS),
        ("Préférences", data.get("allocation_preferences"), PREFERENCES_COLUMNS),
    )
    for label, rows, columns in tables:
        with st.expander(f"{label} — {len(rows or [])} ligne(s)", expanded=True):
            st.dataframe(_frame(rows, columns), hide_index=True)

    if st.button("Retirer la référence et les résultats", key="drop_reference"):
        state.clear_reference()
        st.rerun()


def render() -> None:
    st.header("Écran 1 · Mes besoins")
    _banner()
    st.write(
        "Importer un JSON ou quatre CSV, ou saisir les tables à la main. "
        "La référence alimente le calcul ; elle est validée avant tout lancement."
    )
    if st.session_state.simulation:
        st.caption(
            "Mode démo : le simulateur n'accepte que le cas fourni et les variantes "
            "`W1 / T3 = 9` ou `22`. Utilisez « Charger l'exemple de référence » pour tester."
        )

    method = st.radio(
        "Origine des données",
        ("Importer un JSON", "Importer quatre CSV", "Saisie manuelle"),
        horizontal=True,
        key="import_method",
    )
    if method == "Importer un JSON":
        _import_json()
    elif method == "Importer quatre CSV":
        _import_csv()
    else:
        _manual_editors()

    ref = state.reference()
    st.divider()
    if ref is None:
        st.info("Aucune référence : importez un fichier, saisissez les tables ou chargez l'exemple.")
        return
    _preview(ref["data"], ref.get("origin", "—"))
