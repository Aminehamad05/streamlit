"""Parcours de l'application avec AppTest (Streamlit), en mode demo.

    python tools/apptest_ui.py

Deroule les trois cas attendus du guide : reference, variante a 9, variante a 22.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402


def fresh() -> AppTest:
    sys.argv = ["app.py", "demo"]
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    return app.run()


def fail(app: AppTest, where: str) -> None:
    if app.exception:
        raise AssertionError(f"{where} : {app.exception[0].message}")


def set_reference(app: AppTest) -> AppTest:
    app.radio(key="import_method").set_value("Saisie manuelle")
    app.run()
    app.button(key="seed_example").click()
    app.run()
    app.button(key="manual_validate").click()
    app.run()
    fail(app, "validation de la saisie")
    assert not app.error, [item.value for item in app.error]
    assert "référence" in " ".join(m.value for m in app.success).lower()
    return app


def metrics(app: AppTest) -> dict:
    return {item.label: item.value for item in app.metric}


def goto(app: AppTest, page: str) -> AppTest:
    app.radio(key="nav").set_value(page)
    return app.run()


def run_reference(app: AppTest) -> AppTest:
    goto(app, "2 · Mon planning")
    app.button(key="run_reference").click()
    app.run()
    fail(app, "calcul de la référence")
    return app


def main() -> int:
    app = fresh()
    fail(app, "démarrage")
    assert app.radio(key="nav").value == "1 · Mes besoins"

    app = set_reference(app)
    app = run_reference(app)
    values = metrics(app)
    assert values["Énergie totale"] == "0.746 kWh", values
    assert values["Coût total"] == "0.2238 DT", values
    assert app.session_state["pipeline_calls"] == 1, app.session_state["pipeline_calls"]
    print("écran 1 + écran 2 · référence OK (0.746 kWh, 0.2238 DT, 1 appel)")

    # La reference est conservee et la variante part d'une copie.
    app = goto(app, "Comparer les scénarios")
    app.button(key="cmp_create").click()
    app.run()
    fail(app, "création de la variante")

    app.number_input(key="cmp_value_W1_T3").set_value(9)
    app.run()
    app.button(key="cmp_apply").click()
    app.run()
    fail(app, "application de la variante")
    app.button(key="cmp_run").click()
    app.run()
    fail(app, "recalcul de la variante")
    assert app.session_state["pipeline_calls"] == 2, app.session_state["pipeline_calls"]

    frames = [item.value for item in app.dataframe if "Indicateur" in getattr(item.value, "columns", [])]
    assert frames, "tableau des écarts introuvable"
    deltas = frames[-1]
    index = list(deltas["Indicateur"])
    energy = deltas.iloc[index.index("Énergie (kWh)")]["Écart"]
    cost = deltas.iloc[index.index("Coût (DT)")]["Écart"]
    assert energy == "+0.138", deltas
    assert cost == "+0.0414", deltas
    print("onglet comparaison · variante 9 OK (+0.138 kWh, +0.0414 DT)")

    # Cas 22 : le PLNE est infaisable, les étapes suivantes restent nulles.
    app.number_input(key="cmp_value_W1_T3").set_value(22)
    app.run()
    app.button(key="cmp_apply").click()
    app.run()
    app.button(key="cmp_run").click()
    app.run()
    fail(app, "variante infaisable")
    assert app.session_state["pipeline_calls"] == 3, app.session_state["pipeline_calls"]
    assert app.session_state["variant"]["results"]["scheduling"] is None
    assert app.error and "Variante non optimale" in app.error[0].value
    print("onglet comparaison · variante 22 OK (infaisable, écarts masqués)")

    # Aucun calcul déclenché par la navigation ou l'affichage.
    goto(app, "1 · Mes besoins")
    goto(app, "2 · Mon planning")
    goto(app, "Comparer les scénarios")
    assert app.session_state["pipeline_calls"] == 3, app.session_state["pipeline_calls"]
    print("compteur d'appels stable après navigation OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
