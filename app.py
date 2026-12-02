"""Interface Streamlit du projet R.O — data center existant.

Livrable d'Amine Hamad. Le backend (data_handler.py) et les modeles sont fournis
par les autres membres ; en mode demo, services_ro renvoie un simulateur.
"""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="Projet R.O — Data center",
    page_icon="🖥️",
    layout="wide",
)

import sys  # noqa: E402

from services_ro import services  # noqa: E402

from ui import comparison_view, import_view, planning_view, state  # noqa: E402

mode = sys.argv[1] if len(sys.argv) > 1 else "reel"

try:
    backend, run_pipeline = services(mode)
except Exception as exc:  # noqa: BLE001 - message lisible au demarrage
    st.error(f"Services indisponibles en mode « {mode} » : {exc}")
    st.info("Démonstration : `python -m streamlit run app.py -- demo`")
    st.stop()

simulation = mode in ("demo", "backend")
state.init(mode, backend, run_pipeline, simulation)


def _sidebar() -> str:
    with st.sidebar:
        st.title("Projet R.O")
        st.caption("Maintenance et optimisation d'un data center existant")
        page = st.radio(
            "Navigation",
            (
                "1 · Mes besoins",
                "2 · Mon planning",
                "Comparer les scénarios",
            ),
            key="nav",
        )
        st.divider()
        st.caption(f"Mode : **{mode}**" + (" · simulation sans solveur" if simulation else ""))
        with st.expander("Diagnostic"):
            st.metric("Appels à run_pipeline", st.session_state.pipeline_calls)
            st.caption("Seuls « Calculer » et « Recalculer la variante » incrémentent ce compteur.")
            if st.session_state.call_log:
                st.write(st.session_state.call_log)
        st.divider()
        st.caption("Amine Hamad · interface\n\nYassin Drissi · backend")
    return page


page = _sidebar()

if page.startswith("1"):
    import_view.render()
elif page.startswith("2"):
    planning_view.render()
else:
    comparison_view.render()
