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
import re
import textwrap
import pandas as pd

import sys
# Force l'UTF-8 en sortie, quel que soit l'encodage par défaut de la console
# (corrige un plantage Windows/cp1252 si un caractère spécial est affiché).
if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")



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


def pprint(text, width=100):
    """Comme print(), mais avec un retour à la ligne automatique pour les
    paragraphes de texte trop longs (adapté à la largeur d'écran affichée
    dans Streamlit). Les tableaux (lignes avec alignement par espaces
    multiples, ex. df.to_string()) ne sont pas retouchés pour ne pas casser
    leur mise en colonnes."""
    out_lines = []
    for line in str(text).split("\n"):
        # Heuristique table vs prose : une vraie ligne de tableau a PLUSIEURS zones
        # d'espaces multiples (une par séparation de colonne) ; un simple libellé
        # aligné ("Colonnes             : ...") n'en a qu'une seule -> à retoucher.
        multi_space_zones = len(re.findall(r"  +", line))
        if len(line) > width and multi_space_zones <= 1:
            prefix = ""
            m = re.match(r"^(.*?:\s+)(.*)$", line)
            if m and len(m.group(1)) < 40:
                prefix, line = m.group(1), m.group(2)
            wrapped = textwrap.fill(line, max(width - len(prefix), 20))
            wrapped = "\n".join(
                (prefix + wrapped.splitlines()[0] if i == 0 else " " * len(prefix) + l)
                for i, l in enumerate(wrapped.splitlines())
            )
            out_lines.append(wrapped)
        else:
            out_lines.append(line)
    print("\n".join(out_lines))


def main():
    df = pd.read_excel(FILE_PATH)
    df.columns = df.columns.str.strip()

    section("1. Volumétrie générale")
    pprint(f"Nombre d'offres      : {len(df)}")
    pprint(f"Colonnes             : {list(df.columns)}")

    section("2. Répartition par Type")
    pprint(df["Type"].value_counts().to_string())

    section("3. Répartition par Niveau_offre")
    if "Niveau_offre" in df.columns:
        pprint(df["Niveau_offre"].value_counts().to_string())

    section("4. Croisement Type x Niveau_offre")
    if "Niveau_offre" in df.columns:
        pprint(pd.crosstab(df["Type"], df["Niveau_offre"]).to_string())

    section("5. Répartition par Type Expo (Artiste / Culture)")
    pprint(df["Type Expo"].value_counts().to_string())

    section("6. Inscription (facultative / obligatoire)")
    pprint(df["Inscription"].value_counts().to_string())

    section("7. Durée des Expositions Temporaires (en jours)")
    expo = df[df["Type"] == "Exposition temporaire"].copy()
    if not expo.empty:
        expo["duree_jours"] = (expo["date fin"] - expo["date début"]).dt.days
        pprint(expo[["Thèmatique", "Niveau_offre", "duree_jours"]].to_string(index=False))
        pprint(f"\nDurée moyenne  : {expo['duree_jours'].mean():.0f} jours")
        pprint(f"Durée médiane  : {expo['duree_jours'].median():.0f} jours")
        pprint(f"Durée min/max  : {expo['duree_jours'].min()} / {expo['duree_jours'].max()} jours")

    section("8. Évènements ponctuels : répartition mensuelle")
    evt = df[df["Type"] == "Evènements"].copy()
    if not evt.empty:
        evt["mois"] = evt["date début"].dt.to_period("M")
        pprint(evt[["Thèmatique", "Niveau_offre", "mois"]].sort_values("mois").to_string(index=False))

    section("9. Fenêtre temporelle globale des offres")
    pprint(f"Date début la plus ancienne : {df['date début'].min().date()}")
    pprint(f"Date la plus lointaine (début ou fin) : "
          f"{max(df['date début'].max(), df['date fin'].max()).date()}")

    section("10. Liste complète triée par date de début")
    cols = [c for c in ["Type", "Niveau_offre", "date début", "date fin", "Type Expo", "Thèmatique"] if c in df.columns]
    pprint(df[cols].sort_values("date début").to_string(index=False))

    pprint("\nFin de l'analyse.")


if __name__ == "__main__":
    main()
