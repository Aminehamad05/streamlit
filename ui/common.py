"""Elements partages : bandeau de simulation et telechargement du ZIP."""

from __future__ import annotations

from copy import deepcopy

import streamlit as st

from . import core


def simulation_banner() -> None:
    if st.session_state.get("simulation"):
        st.warning(
            "**Simulation sans solveur** — données et résultats de démonstration, "
            "aucun calcul Gurobi n'est exécuté."
        )


def download_results(data, results, kind: str, label: str) -> None:
    """Genere le ZIP a la demande ; aucun calcul de planning n'est declenche."""
    if results is None:
        return
    backend = st.session_state.backend
    try:
        payload = backend.export_results(deepcopy(data), results)
    except Exception as exc:  # noqa: BLE001 - on montre le detail
        st.error(f"Export impossible : {exc}")
        return

    name = core.export_name(kind, results, st.session_state.simulation)
    st.download_button(
        label,
        data=payload,
        file_name=name,
        mime="application/zip",
        key=f"download_{kind}",
    )
    if core.is_partial(results):
        st.caption("Export **partiel** : une étape au moins n'est pas optimale (étape à `null`).")
