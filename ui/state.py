"""Etat de session : la reference et la variante gardent chacune leurs donnees et
leurs resultats, et aucun calcul n'est lance hors d'un clic explicite.
"""

from __future__ import annotations

from copy import deepcopy

import streamlit as st

from . import core


def init(mode: str, backend, run_pipeline, simulation: bool) -> None:
    ss = st.session_state
    ss.setdefault("mode", mode)
    ss.setdefault("simulation", simulation)
    ss.setdefault("backend", backend)
    ss.setdefault("run_pipeline", run_pipeline)
    ss.setdefault("ref", None)
    ss.setdefault("variant", None)
    ss.setdefault("pipeline_calls", 0)
    ss.setdefault("call_log", [])


def reference():
    return st.session_state.ref


def variant():
    return st.session_state.variant


def errors(data) -> list[str]:
    try:
        return st.session_state.backend.validate_data(data) or []
    except Exception as exc:  # noqa: BLE001 - on affiche l'erreur telle quelle
        return [str(exc)]


def set_reference(data, origin: str) -> None:
    """Nouvelle reference : elle efface la variante et tout resultat perime."""
    st.session_state.ref = {
        "data": deepcopy(data),
        "results": None,
        "origin": origin,
        "fingerprint": core.fingerprint(data),
    }
    st.session_state.variant = None
    st.session_state.pop("variant_cell", None)


def clear_reference() -> None:
    st.session_state.ref = None
    st.session_state.variant = None


def _call(label: str, data):
    """Un seul point d'entree vers run_pipeline, pour compter les appels."""
    ss = st.session_state
    ss.pipeline_calls += 1
    ss.call_log.append(label)
    try:
        return ss.run_pipeline(deepcopy(data))
    except Exception as exc:  # noqa: BLE001 - statut error, jamais de repli automatique
        return {
            "selection": {"status": "error", "message": f"run_pipeline : {exc}"},
            "scheduling": None,
            "allocation": None,
        }


def compute_reference() -> None:
    ref = st.session_state.ref
    if ref is None:
        return
    ref["results"] = _call("référence", ref["data"])


def stale_results() -> bool:
    """Vrai si les resultats affiches ne correspondent plus aux donnees."""
    ref = st.session_state.ref
    if ref is None or ref["results"] is None:
        return False
    return ref["fingerprint"] != core.fingerprint(ref["data"])


def start_variant():
    """Copie independante de la reference (changes vide, page 11)."""
    ref = st.session_state.ref
    if ref is None:
        return "Aucune référence à copier."
    try:
        data = st.session_state.backend.apply_scenario(deepcopy(ref["data"]), {})
    except Exception as exc:  # noqa: BLE001
        return str(exc)
    st.session_state.variant = {"data": data, "results": None, "changed": None}
    return None


def apply_variant_cell(workload_id: str, period_id: str, value: float) -> list[str]:
    """Edite une seule cellule de demande sur la copie, puis valide la copie."""
    ref = st.session_state.ref
    if ref is None:
        return ["Aucune référence."]
    try:
        data = st.session_state.backend.apply_scenario(deepcopy(ref["data"]), {})
    except Exception as exc:  # noqa: BLE001
        return [str(exc)]
    target = next(
        (
            row
            for row in data.get("workloads", [])
            if row.get("workload_id") == workload_id and row.get("period_id") == period_id
        ),
        None,
    )
    if target is None:
        return [f"Cellule inconnue : {workload_id} / {period_id}"]
    target["cpu_demand"] = value
    found = errors(data)
    if found:
        return found
    st.session_state.variant = {
        "data": data,
        "results": None,
        "changed": (workload_id, period_id, value),
    }
    return []


def invalidate_variant() -> None:
    """Toute modification invalide les anciens resultats de la variante."""
    current = st.session_state.variant
    if current is not None:
        current["results"] = None


def compute_variant() -> None:
    current = st.session_state.variant
    if current is None:
        return
    current["results"] = _call("variante", current["data"])


def reset_counters() -> None:
    st.session_state.pipeline_calls = 0
    st.session_state.call_log = []
