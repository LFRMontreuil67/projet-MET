"""
Analyse descriptive — projetMET_Evt.xlsx (référentiel des offres)
============================================================================
Fichier de type REFERENTIEL, petit volume : une ligne = une offre
(Exposition Temporaire ou Évènement), avec un niveau (Standard/Gold/Platinium).
Métriques adaptées : dénombrement par type/niveau, durée des expositions,
répartition temporelle, taux d'inscription obligatoire.

Usage : python analyse_evt.py
"""

import os
import pandas as pd


def find_project_root(start_path, marker="09_Data"):
    """Remonte l'arborescence depuis start_path jusqu'à trouver un dossier
    contenant marker (ex. '09_Data'). Fonctionne quel que soit l'endroit
    d'où le script est appelé (ligne de commande, subprocess depuis Streamlit, etc.)."""
    path = os.path.abspath(start_path)
    while True:
        if os.path.isdir(os.path.join(path, marker)):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            raise FileNotFoundError(
                f"Impossible de localiser un dossier '{marker}' en remontant depuis {start_path}"
            )
        path = parent


PROJECT_ROOT = find_project_root(os.path.abspath(__file__))
DATA_DIR = os.path.join(PROJECT_ROOT, "09_Data")
FILE_PATH = os.path.join(DATA_DIR, "projetMET_Evt.xlsx")


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def main():
    df = pd.read_excel(FILE_PATH)
    df.columns = df.columns.str.strip()

    section("1. Volumétrie générale")
    print(f"Nombre d'offres      : {len(df)}")
    print(f"Colonnes             : {list(df.columns)}")

    section("2. Répartition par Type")
    print(df["Type"].value_counts().to_string())

    section("3. Répartition par Niveau_offre")
    if "Niveau_offre" in df.columns:
        print(df["Niveau_offre"].value_counts().to_string())

    section("4. Croisement Type x Niveau_offre")
    if "Niveau_offre" in df.columns:
        print(pd.crosstab(df["Type"], df["Niveau_offre"]).to_string())

    section("5. Répartition par Type Expo (Artiste / Culture)")
    print(df["Type Expo"].value_counts().to_string())

    section("6. Inscription (facultative / obligatoire)")
    print(df["Inscription"].value_counts().to_string())

    section("7. Durée des Expositions Temporaires (en jours)")
    expo = df[df["Type"] == "Exposition temporaire"].copy()
    if not expo.empty:
        expo["duree_jours"] = (expo["date fin"] - expo["date début"]).dt.days
        print(expo[["Thèmatique", "Niveau_offre", "duree_jours"]].to_string(index=False))
        print(f"\nDurée moyenne  : {expo['duree_jours'].mean():.0f} jours")
        print(f"Durée médiane  : {expo['duree_jours'].median():.0f} jours")
        print(f"Durée min/max  : {expo['duree_jours'].min()} / {expo['duree_jours'].max()} jours")

    section("8. Évènements ponctuels : répartition mensuelle")
    evt = df[df["Type"] == "Evènements"].copy()
    if not evt.empty:
        evt["mois"] = evt["date début"].dt.to_period("M")
        print(evt[["Thèmatique", "Niveau_offre", "mois"]].sort_values("mois").to_string(index=False))

    section("9. Fenêtre temporelle globale des offres")
    print(f"Date début la plus ancienne : {df['date début'].min().date()}")
    print(f"Date la plus lointaine (début ou fin) : "
          f"{max(df['date début'].max(), df['date fin'].max()).date()}")

    section("10. Liste complète triée par date de début")
    cols = [c for c in ["Type", "Niveau_offre", "date début", "date fin", "Type Expo", "Thèmatique"] if c in df.columns]
    print(df[cols].sort_values("date début").to_string(index=False))

    print("\nFin de l'analyse.")


if __name__ == "__main__":
    main()
