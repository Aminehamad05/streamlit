"""Écran 2 · Mon planning — un seul appel a run_pipeline par clic."""

from __future__ import annotations

import streamlit as st

from . import charts, common, core, state


def _status_block(results) -> None:
    columns = st.columns(len(core.STEPS))
    for column, (key, _, label) in zip(columns, core.STEPS):
        with column:
            st.markdown(f"**{label}**")
            st.markdown(f"`{core.status_label(core.step_status(results, key))}`")

    key, status = core.first_blocking(results)
    if key is None:
        st.success("Les trois étapes sont optimales : planning, activation et répartition validés.")
        return

    message = core.step_message(results, key)
    text = f"Première étape bloquée : **{core.STEP_LABELS[key]}** — {core.status_label(status)}. {message}"
    if status is None:
        st.info(text + " Étape non exécutée : ses indicateurs restent vides.")
    elif status == "infeasible":
        st.error(text)
    elif status == "error":
        st.error(text)
    else:
        st.warning(text + " La suite n'est pas lancée.")

    if core.is_license_error(results):
        st.info(
            "Une erreur de licence n'implique pas que le planning soit impossible : "
            "le modèle n'a pas pu être résolu."
        )


def _kpis(results) -> None:
    scheduling = results.get("scheduling") or {}
    selection = results.get("selection") or {}
    allocation = results.get("allocation") or {}

    columns = st.columns(4)
    with columns[0]:
        st.metric("Énergie totale", f"{core.fmt(scheduling.get('total_energy_kwh'))} kWh")
    with columns[1]:
        st.metric("Coût total", f"{core.fmt(scheduling.get('total_electricity_cost_dt'))} DT")
    with columns[2]:
        st.metric("Score PLNE (maintenance)", core.fmt(selection.get("objective_value")))
    with columns[3]:
        st.metric("Score PL (répartition)", core.fmt(allocation.get("objective_value")))
    st.caption("Les deux scores restent séparés du coût en DT : ils ne s'additionnent pas.")


def _validation_controls() -> None:
    ref = state.reference()
    found = state.errors(ref["data"])

    if found:
        st.error("Données invalides — le lancement reste bloqué :\n\n- " + "\n- ".join(str(e) for e in found))
        return

    if state.stale_results():
        st.warning("Les résultats affichés ne correspondent plus aux données : relancez le calcul.")

    if st.button("Calculer", type="primary", key="run_reference"):
        state.compute_reference()


def _selection_section(data, results) -> None:
    st.subheader("État des serveurs")
    st.dataframe(core.maintenance_grid(data, results), hide_index=True)
    st.caption(
        "La maintenance prime sur l'état allumé/éteint. Sans résultat PLM, seule la "
        "disponibilité est affichée ; avec un planning validé, « Allumé » ou « Éteint »."
    )


def _scheduling_section(data, results) -> None:
    st.subheader("Cœurs prévus et consommation")
    st.dataframe(core.period_frame(data, results), hide_index=True)
    _kpis(results)

    charts.power_chart(data, results)
    charts.energy_cost_chart(data, results)


def _allocation_section(data, results) -> None:
    st.subheader("Répartition des cœurs entre les charges")
    st.dataframe(core.allocation_frame(data, results), hide_index=True)
    charts.coverage_chart(data, results)

    with st.expander("Utilisation du parc disponible"):
        st.dataframe(core.utilisation_frame(data, results), hide_index=True)
        st.caption("Utilisation = CPU prévu ÷ capacité disponible de la période.")

    with st.expander("Détail des allocations (serveur × charge × période)"):
        rows = results["allocation"].get("allocations") or []
        st.dataframe(
            [
                {
                    "Serveur": row["server_id"],
                    "Charge": row["workload_id"],
                    "Période": row["period_id"],
                    "Cœurs alloués": row["allocated_cpu"],
                }
                for row in rows
            ],
            hide_index=True,
        )


def render() -> None:
    st.header("Écran 2 · Mon planning")
    common.simulation_banner()

    ref = state.reference()
    if ref is None:
        st.info("Importez ou saisissez d'abord les données dans l'écran « Mes besoins ».")
        return

    data = ref["data"]
    _validation_controls()

    results = ref["results"]
    if results is None:
        st.info("Aucun calcul pour cette référence. « Calculer » lance les trois modèles une seule fois.")
        return

    st.divider()
    _status_block(results)

    if core.step_status(results, "selection") == "optimal":
        _selection_section(data, results)
    if core.step_status(results, "scheduling") == "optimal":
        _scheduling_section(data, results)
    if core.step_status(results, "allocation") == "optimal":
        _allocation_section(data, results)

    st.divider()
    st.subheader("Télécharger")
    common.download_results(data, results, "reference", "Télécharger le scénario de référence (ZIP)")
    st.caption(
        "Le ZIP contient `input.json`, `results.json` et les tables disponibles. "
        "Une étape non exécutée reste à `null`."
    )
