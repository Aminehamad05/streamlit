# Interface Streamlit — livrable d'Amine Hamad

Projet R.O — maintenance et optimisation d'un data center existant (INSAT / RT3).
Ce document couvre uniquement l'interface : `app.py`, `ui/`, `docs/ui.md` et `docs/captures/`.

## Environnement

| Élément | Version |
|---|---|
| Python | 3.13.14 |
| Streamlit | 1.68.0 |
| pandas / altair | fournis avec Streamlit (aucune installation séparée) |
| Playwright | 1.x, uniquement pour produire `docs/captures/` (facultatif) |
| Gurobi | non installé, non requis pour l'interface |

Installation :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install streamlit
```

## Lancement

```powershell
# démonstration, sans solveur ni backend
python -m streamlit run app.py -- demo

# interface réelle (nécessite data_handler.py et les trois modules de solveurs)
python -m streamlit run app.py
```

`app.py` reprend exactement le choix de services de la page 12 du guide :

```python
import sys
from services_ro import services
mode = sys.argv[1] if len(sys.argv) > 1 else "reel"
backend, run_pipeline = services(mode)
```

Aucun repli automatique : si le mode réel échoue (module ou licence), l'erreur est
affichée et le mode démo n'est pas activé silencieusement.

## Fichiers

```
app.py                  point d'entrée, mode, navigation, compteur d'appels
ui/core.py              lecture des résultats, tableaux et écarts (sans Streamlit)
ui/state.py             couples (données, résultats), comptage des appels
ui/import_view.py       écran 1 · Mes besoins (JSON, 4 CSV, saisie manuelle)
ui/planning_view.py     écran 2 · Mon planning
ui/comparison_view.py   onglet · Comparer les scénarios
ui/charts.py            puissance, énergie, coût, couverture (Altair)
ui/common.py            bandeau « Simulation sans solveur », export ZIP
tools/selfcheck_ui.py   auto-contrôle de la lecture des résultats
tools/apptest_ui.py     parcours complet de l'application via AppTest
tools/capture_ui.py     captures d'écran (Playwright)
```

## Contrat respecté

- Un seul appel à `run_pipeline(data)` par scénario ; seuls **Calculer** et
  **Recalculer la variante** l'incrémentent. Le compteur est visible dans la barre
  latérale, rubrique « Diagnostic ».
- Les couples `(données, résultats)` de la référence et de la variante sont stockés
  séparément dans `st.session_state` ; une nouvelle référence efface la variante.
- Les listes de dictionnaires, les octets et les valeurs numériques non arrondies
  sont transmis tels quels ; les identifiants restent du texte et l'ordre des
  périodes est conservé.
- `ValueError` est interceptée et le détail est affiché.
- La maintenance prime sur l'état allumé/éteint dans la grille serveur × période.
- Les deux scores (PLNE et PL) restent séparés du coût en DT.
- Une étape non optimale masque ses propres indicateurs ; l'export correspondant est
  marqué **partiel** et conserve le message d'échec.
- En modes `demo` et `backend`, chaque vue affiche « Simulation sans solveur » et les
  téléchargements sont préfixés par `SIMULATION_`.

## Parcours de test (mode démo)

```powershell
python verifier.py demo        # attendu : demo 5 OK / demo 9 OK / demo 22 OK
python tools/selfcheck_ui.py   # lecture des résultats
python tools/apptest_ui.py     # parcours complet des trois écrans
```

1. **Écran 1** — choisir « Saisie manuelle », cliquer
   « Charger l'exemple de référence dans l'éditeur », puis « Valider la saisie ».
   La référence est acceptée, la variante est effacée.
   L'import JSON de `data/exemple_commun.json` et les quatre CSV avec 1 h produisent
   les mêmes données.
2. **Écran 2** — « Calculer » : 12 lignes de maintenance, 12 de planning, 24
   d'allocation ; 0,746 kWh et 0,2238 DT ; scores 14 (PLNE) et 19 (PL).
3. **Comparer** — créer la variante, passer `W1 / T3` de 5 à 9, valider, recalculer :
   +0,138 kWh et +0,0414 DT ; la référence garde 5.
4. Passer `W1 / T3` à 22 : PLNE infaisable, étapes suivantes à `null`, écarts masqués,
   export `SIMULATION_PARTIEL_…`, aucun écart affiché.
5. Télécharger chaque scénario et rouvrir le ZIP : `input.json`, `results.json` et les
   tables disponibles ; `input.json` se réimporte.

## Résultats observés

| Cas | Attendu | Observé |
|---|---|---|
| 5 · référence | 0,746 kWh ; 0,2238 DT ; scores 14 / 19 | conforme |
| 9 · variante | +0,138 kWh ; +0,0414 DT | conforme |
| 22 · variante | PLNE `infeasible`, `scheduling` et `allocation` à `null` | conforme |
| Compteur | 1 appel par calcul, 0 à la navigation | 1 / 2 / 3 puis stable |
| Export | ZIP complet, réimportable, préfixé `SIMULATION_` | conforme |

Captures : `docs/captures/01_saisie.png`, `02_planning.png`, `03_comparaison.png`,
`04_erreur.png`. Les quatre vues sont en mode démo et portent le bandeau
« Simulation sans solveur ». Elles sont produites automatiquement par
`python tools/capture_ui.py` (serveur lancé sur le port 8501, captures pleine page).

## Limites connues

- En mode `demo`, le simulateur n'accepte que le cas fourni et `W1 / T3 ∈ {5, 9, 22}` ;
  la saisie libre est donc volontairement bridée. Le mode réel valide les données avec
  `data_handler.validate_data`.
- L'interface ne calcule aucun planning : elle n'affiche que ce que `run_pipeline`
  renvoie. Sans licence ou sans module, elle montre le statut `error` et son message.
- La capacité est exprimée en cœurs CPU ; la RAM et l'hétérogénéité des périodes sont
  hors périmètre, comme indiqué page 6 du guide.
- Le planning est une recommandation : aucun serveur n'est commandé.
