"""Capture les ecrans de l'application dans docs/captures (Playwright, mode demo).

    python tools/capture_ui.py

Le serveur doit tourner sur http://localhost:8501 :

    python -m streamlit run app.py -- demo --server.headless true
"""

from __future__ import annotations

import io
import time
import urllib.request
import zipfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "captures"
BASE = "http://localhost:8501"
TIMEOUT = 30_000


def wait_ready() -> None:
    for _ in range(90):
        try:
            urllib.request.urlopen(BASE + "/_stcore/health", timeout=2)
            return
        except Exception:  # noqa: BLE001
            time.sleep(1)
    raise SystemExit("Streamlit ne repond pas sur " + BASE)


def choose(page, group: str, label: str) -> None:
    """Selectionne une option de radio (le label recouvre l'input)."""
    page.get_by_role("radiogroup", name=group).get_by_text(label, exact=True).click(force=True)
    page.wait_for_timeout(700)


EXPAND_CSS = """
html, body { height: auto !important; overflow: visible !important; }
[data-testid="stAppViewContainer"], [data-testid="stMain"] {
  height: auto !important; overflow: visible !important;
}
[data-testid="stHeader"] { display: none !important; }
"""


def fullshot(page, name: str) -> None:
    """Agrandit la fenetre a la hauteur du contenu (l'app occupe 100vh)."""
    page.add_style_tag(content=EXPAND_CSS)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(400)
    measured = page.evaluate(
        """() => {
            const main = document.querySelector('[data-testid="stMain"]');
            const block = document.querySelector('[data-testid="stMainBlockContainer"]');
            return Math.max(
                main ? main.scrollHeight : 0,
                block ? block.scrollHeight : 0,
                document.body.scrollHeight
            );
        }"""
    )
    height = max(1000, min(int(measured) + 120, 12000))
    page.set_viewport_size({"width": 1500, "height": height})
    page.wait_for_timeout(600)
    page.screenshot(path=str(OUT / name))
    page.set_viewport_size({"width": 1500, "height": 1100})
    print("capture", name, "hauteur", height)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    wait_ready()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1500, "height": 1100})
        page.goto(BASE, wait_until="networkidle")
        expect(page.get_by_role("heading", name="Écran 1 · Mes besoins")).to_be_visible(timeout=TIMEOUT)

        choose(page, "Origine des données", "Saisie manuelle")
        page.get_by_role("button", name="Charger l'exemple de référence dans l'éditeur").click()
        page.get_by_role("button", name="Valider la saisie").click()
        expect(page.get_by_text("Saisie valide")).to_be_visible(timeout=TIMEOUT)
        page.wait_for_timeout(600)
        fullshot(page, "01_saisie.png")

        choose(page, "Navigation", "2 · Mon planning")
        expect(page.get_by_role("heading", name="Écran 2 · Mon planning")).to_be_visible(timeout=TIMEOUT)
        page.get_by_role("button", name="Calculer").click()
        expect(page.get_by_text("Les trois étapes sont optimales")).to_be_visible(timeout=TIMEOUT)
        page.wait_for_timeout(800)

        metrics = page.get_by_text("0.746 kWh")
        expect(metrics.first).to_be_visible(timeout=TIMEOUT)

        with page.expect_download() as download_info:
            page.get_by_role("button", name="Télécharger le scénario de référence (ZIP)").click()
        download = download_info.value
        payload = Path(download.path()).read_bytes()
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            names = set(archive.namelist())
        assert {"input.json", "results.json", "maintenance.csv", "schedule.csv", "allocations.csv"} <= names, names
        assert download.suggested_filename.startswith("SIMULATION_"), download.suggested_filename
        print("export reference OK :", download.suggested_filename, sorted(names))

        fullshot(page, "02_planning.png")

        choose(page, "Navigation", "Comparer les scénarios")
        page.get_by_role("button", name="Créer la variante (copie de la référence)").click()
        expect(page.get_by_label("Cœurs demandés (variante)")).to_be_visible(timeout=TIMEOUT)

        champ = page.get_by_label("Cœurs demandés (variante)")
        champ.fill("9")
        champ.press("Enter")
        page.wait_for_timeout(1200)
        page.get_by_role("button", name="Valider la modification").click()
        expect(page.get_by_text("Variante prête")).to_be_visible(timeout=TIMEOUT)
        page.get_by_role("button", name="Recalculer la variante").click()
        expect(page.get_by_text("Valeurs avant / après")).to_be_visible(timeout=TIMEOUT)
        page.wait_for_timeout(800)
        fullshot(page, "03_comparaison.png")

        champ = page.get_by_label("Cœurs demandés (variante)")
        champ.fill("22")
        champ.press("Enter")
        page.wait_for_timeout(1200)
        page.get_by_role("button", name="Valider la modification").click()
        expect(page.get_by_text("Variante prête")).to_be_visible(timeout=TIMEOUT)
        page.get_by_role("button", name="Recalculer la variante").click()
        expect(page.get_by_text("Variante non optimale")).to_be_visible(timeout=TIMEOUT)
        page.wait_for_timeout(600)
        fullshot(page, "04_erreur.png")

        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
