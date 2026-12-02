# Projet R.O — interface Streamlit

Livrable d'**Amine Hamad** : l'interface Streamlit du projet « maintenance et
optimisation d'un data center existant » (INSAT / RT3). Le backend de données
(`data_handler.py`) et les solveurs sont les livrables de Yassin Drissi et de
l'équipe PLNE / PLM / PL.

## Démarrage rapide (démonstration, sans Gurobi)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install streamlit
python -m streamlit run app.py -- demo
```

Puis : **1 · Mes besoins** → « Saisie manuelle » → « Charger l'exemple de
référence dans l'éditeur » → « Valider la saisie » → **2 · Mon planning** →
« Calculer » → onglet **Comparer les scénarios**.

Mode réel (nécessite `data_handler.py` et les modules de solveurs) :

```powershell
python -m streamlit run app.py
```

## Contenu

| Fichier | Rôle |
|---|---|
| `app.py` | point d'entrée, choix des services, navigation |
| `ui/` | écrans 1 et 2, onglet de comparaison, graphiques, état |
| `docs/ui.md` | environnement, lancement, parcours de test, résultats observés |
| `docs/captures/` | captures de la saisie, du planning, de la comparaison et d'une erreur |
| `tools/` | auto-contrôles (`selfcheck_ui.py`, `apptest_ui.py`) et captures |
| `data/`, `demo_ro.py`, `pipeline.py`, `services_ro.py`, `verifier.py` | kit fourni, **inchangé** |

## Vérifications

```powershell
python verifier.py demo            # demo 5 OK / demo 9 OK / demo 22 OK
python tools/selfcheck_ui.py       # lecture des résultats
python tools/apptest_ui.py         # parcours complet des trois écrans
```

Mode démo : chaque vue affiche « Simulation sans solveur » et les exports sont
préfixés par `SIMULATION_` (et `PARTIEL_` si une étape n'est pas optimale).
