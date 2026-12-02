"""Graphiques Altair (fourni avec Streamlit) pour la puissance, l'energie et la couverture."""

from __future__ import annotations

import altair as alt
import streamlit as st

from . import core

# Streamlit >= 1.49 remplace use_container_width par width="stretch".
_NEW_WIDTH_API = tuple(int(part) for part in st.__version__.split(".")[:2]) >= (1, 49)


def _show(chart) -> None:
    if _NEW_WIDTH_API:
        st.altair_chart(chart, width="stretch")
    else:  # anciennes versions
        st.altair_chart(chart, use_container_width=True)


def power_chart(data, results) -> None:
    wide = core.power_frame(data, results)
    if wide.empty:
        return
    long = wide.melt(id_vars="Période", var_name="Serveur", value_name="Puissance (W)")
    chart = (
        alt.Chart(long)
        .mark_bar()
        .encode(
            x=alt.X("Période:N", sort=None, title="Période"),
            y=alt.Y("Puissance (W):Q", title="Puissance (W)"),
            color=alt.Color("Serveur:N", title="Serveur"),
            tooltip=["Période", "Serveur", "Puissance (W)"],
        )
        .properties(height=260, title="Puissance par période")
    )
    _show(chart)


def energy_cost_chart(data, results) -> None:
    frame = core.period_frame(data, results)
    if frame.empty:
        return
    numeric = frame.iloc[:-1].copy()  # sans la ligne Total
    numeric["Énergie (kWh)"] = numeric["Énergie (kWh)"].astype(float)
    numeric["Coût (DT)"] = numeric["Coût (DT)"].astype(float)

    left, right = st.columns(2)
    with left:
        _show(
            alt.Chart(numeric)
            .mark_bar(color="#2f6f9f")
            .encode(
                x=alt.X("Période:N", sort=None, title="Période"),
                y=alt.Y("Énergie (kWh):Q", title="Énergie (kWh)"),
                tooltip=["Période", "Énergie (kWh)"],
            )
            .properties(height=220, title="Énergie par période")
        )
    with right:
        _show(
            alt.Chart(numeric)
            .mark_bar(color="#8a6d3b")
            .encode(
                x=alt.X("Période:N", sort=None, title="Période"),
                y=alt.Y("Coût (DT):Q", title="Coût (DT)"),
                tooltip=["Période", "Coût (DT)"],
            )
            .properties(height=220, title="Coût par période")
        )


def coverage_chart(data, results) -> None:
    frame = core.coverage_frame(data, results)
    if frame.empty:
        return
    long = frame.melt(
        id_vars=["Période", "Charge"],
        value_vars=["Demandé", "Alloué"],
        var_name="Série",
        value_name="Cœurs",
    )
    chart = (
        alt.Chart(long)
        .mark_bar()
        .encode(
            x=alt.X("Période:N", sort=None, title="Période"),
            xOffset=alt.XOffset("Série:N"),
            y=alt.Y("Cœurs:Q"),
            color=alt.Color(
                "Série:N",
                scale=alt.Scale(domain=["Demandé", "Alloué"], range=["#b8c2cc", "#2f6f9f"]),
                title="",
            ),
            tooltip=["Période", "Charge", "Série", "Cœurs"],
        )
        .properties(height=220, width=200)
        .facet(column=alt.Column("Charge:N", title="Charge"))
    )
    _show(chart)
