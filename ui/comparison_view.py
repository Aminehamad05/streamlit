"""Onglet · Comparer les scénarios — reference intacte, variante independante."""

from __future__ import annotations

import streamlit as st

from . import common, core, state


def _demand_value(data, workload_id, period_id):
    for row in data.get("workloads", []):
        if row.get("workload_id") == workload_id and row.get("period_id") == period_id:
            return row.get("cpu_demand")
    return 0


def _default_index(options, wanted, fallback):
    if wanted in options:
        return options.index(wanted)
    if fallback in options:
        return options.index(fallback)
    return 0


def _editor(reference, variant) -> dict:
    handles = sorted({row["workload_id"] for row in variant["data"].get("workloads", [])})
    periods = [row["period_id"] for row in variant["data"].get("periods", [])]
    changed = variant.get("changed") or (None, None, None)

    columns = st.columns([1, 1, 1, 1])
    with columns[0]:
        workload_id = st.selectbox(
            "Charge",
            handles,
            index=_default_index(handles, changed[0], "W1"),
            key="cmp_workload",
        )
    with columns[1]:
        period_id = st.selectbox(
            "Période",
            periods,
            index=_default_index(periods, changed[1], "T3"),
            key="cmp_period",
        )
    with columns[2]:
        reference_value = _demand_value(reference["data"], workload_id, period_id)
        st.metric("Référence", core.fmt(reference_value))
    with columns[3]:
        value = st.number_input(
            "Cœurs demandés (variante)",
            min_value=0.0,
            value=float(_demand_value(variant["data"], workload_id, period_id)),
            step=1.0,
            format="%.4f",
            key=f"cmp_value_{workload_id}_{period_id}",
            on_change=state.invalidate_variant,
        )

    st.caption(
        "Modifier la demande invalide immédiatement les anciens résultats de la variante. "
        "La référence n'est jamais touchée."
    )
    if variant.get("changed"):
        changed_id, changed_period, changed_value = variant["changed"]
        reference_changed = _demand_value(reference["data"], changed_id, changed_period)
        st.info(
            f"Variante en vigueur : {changed_id} / {changed_period} = "
            f"{core.fmt(changed_value)} cœurs (référence {core.fmt(reference_changed)})."
        )

    actions = st.columns([1, 1, 1])
    with actions[0]:
        apply = st.button("Valider la modification", key="cmp_apply")
    with actions[1]:
        rerun = st.button("Recalculer la variante", type="primary", key="cmp_run")
    with actions[2]:
        reset = st.button("Réinitialiser la variante", key="cmp_reset")

    if reset:
        st.session_state.variant = None
        st.rerun()

    if apply:
        found = state.apply_variant_cell(workload_id, period_id, value)
        if found:
            st.error("Modification refusée :\n\n- " + "\n- ".join(str(item) for item in found))
        else:
            st.success(
                f"Variante prête : {workload_id} / {period_id} = {core.fmt(value)} cœurs. "
                "Recalculer lance les trois modèles."
            )

    if rerun:
        state.compute_variant()

    return state.variant() or variant


def _comparison(reference, variant) -> None:
    ref_results = reference["results"]
    var_results = variant.get("results")
    if var_results is None:
        st.info("Aucun résultat pour la variante : « Recalculer la variante » lance les trois modèles.")
        return

    st.subheader("Statuts")
    st.dataframe(core.status_frame(ref_results, var_results), hide_index=True)

    if core.all_optimal(var_results) and core.all_optimal(ref_results):
        st.subheader("Valeurs avant / après")
        st.dataframe(core.comparison_frame(ref_results, var_results), hide_index=True)
        st.caption("Écart = variante − référence. Un dénominateur nul affiche « sans objet ».")

        st.subheader("Planning de chaque scénario")
        left, right = st.columns(2)
        with left:
            st.markdown("**Référence**")
            st.dataframe(core.maintenance_grid(reference["data"], ref_results), hide_index=True)
        with right:
            st.markdown("**Variante**")
            st.dataframe(core.maintenance_grid(variant["data"], var_results), hide_index=True)
    else:
        key, status = core.first_blocking(var_results)
        if key is None:
            key, status = core.first_blocking(ref_results)
        message = core.step_message(var_results, key) if var_results else ""
        st.error(
            f"Variante non optimale — **{core.STEP_LABELS.get(key, 'référence')}** "
            f"({core.status_label(status)}). {message} Les écarts sont masqués ; "
            "la référence reste la seule base valide."
        )

    st.divider()
    st.subheader("Télécharger chaque scénario")
    left, right = st.columns(2)
    with left:
        common.download_results(
            reference["data"], ref_results, "reference", "Télécharger la référence (ZIP)"
        )
    with right:
        common.download_results(
            variant["data"], var_results, "variante", "Télécharger la variante (ZIP)"
        )


def render() -> None:
    st.header("Onglet · Comparer les scénarios")
    common.simulation_banner()

    reference = state.reference()
    if reference is None or reference["results"] is None:
        st.info("Lancez d'abord le calcul de la référence dans l'écran « Mon planning ».")
        return

    variant = state.variant()
    if variant is None:
        st.write(
            "La variante est une copie indépendante de la référence : on y change une seule "
            "demande, puis on relance les trois modèles. La référence reste intacte."
        )
        if st.button("Créer la variante (copie de la référence)", type="primary", key="cmp_create"):
            problem = state.start_variant()
            if problem:
                st.error(problem)
            else:
                st.rerun()
        return

    variant = _editor(reference, variant)
    st.divider()
    _comparison(reference, variant)
