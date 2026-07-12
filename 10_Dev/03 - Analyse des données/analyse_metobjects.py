"""
Analyse descriptive — v0_4-MetObjects.xlsx (référentiel des œuvres du MET)
============================================================================
Fichier de type REFERENTIEL : une ligne = une œuvre du MET.
Métriques adaptées : volumétrie, taux de complétude, répartitions par
département/culture/classification, mise en avant (Is_Highlight), domaine public.

Usage : python analyse_metobjects.py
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
FILE_PATH = os.path.join(DATA_DIR, "v0_4-MetObjects.xlsx")


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def main():
    df = pd.read_excel(FILE_PATH)

    section("1. Volumétrie générale")
    print(f"Nombre d'œuvres      : {len(df)}")
    print(f"Nombre de colonnes   : {df.shape[1]}")
    print(f"Colonnes             : {list(df.columns)}")

    section("2. Taux de complétude (valeurs manquantes)")
    completude = (1 - df.isna().mean()).sort_values(ascending=False) * 100
    print(completude.round(1).to_string())

    section("3. Répartition par Département")
    dept_counts = df["Department"].value_counts()
    dept_pct = (dept_counts / len(df) * 100).round(1)
    print(pd.DataFrame({"Nb_oeuvres": dept_counts, "Part_%": dept_pct}).to_string())

    section("4. Œuvres mises en avant (Is_Highlight)")
    global_rate = df["Is_Highlight"].mean() * 100
    print(f"Taux global Is_Highlight = VRAI : {global_rate:.1f}%")
    by_dept = df.groupby("Department")["Is_Highlight"].mean().sort_values(ascending=False) * 100
    print("\nTaux Is_Highlight par département :")
    print(by_dept.round(1).to_string())

    section("5. Domaine public (Is Public Domain)")
    if "Is Public Domain" in df.columns:
        pd_rate = df["Is Public Domain"].mean() * 100
        print(f"Taux global 'Is Public Domain' = VRAI : {pd_rate:.1f}%")

    section("6. Artistes")
    generic = {"unknown", "unidentified", "unidentified artist(s)", "various artists", "anonymous"}
    with_artist = df.dropna(subset=["Artist_Name"]).copy()
    with_artist["artist_clean"] = with_artist["Artist_Name"].astype(str).str.strip()
    real_artists = with_artist[~with_artist["artist_clean"].str.lower().isin(generic)]
    print(f"Œuvres sans artiste renseigné      : {df['Artist_Name'].isna().sum()} ({df['Artist_Name'].isna().mean()*100:.1f}%)")
    print(f"Artistes distincts (hors génériques) : {real_artists['artist_clean'].nunique()}")
    print("\nTop 10 artistes les plus représentés (hors génériques) :")
    print(real_artists["artist_clean"].value_counts().head(10).to_string())

    section("7. Classification (Class_level_ 1)")
    if "Class_level_ 1" in df.columns:
        print(df["Class_level_ 1"].value_counts().head(10).to_string())

    section("8. Culture")
    if "Culture" in df.columns:
        print(f"Cultures distinctes : {df['Culture'].nunique()}")
        print("\nTop 10 cultures les plus représentées :")
        print(df["Culture"].value_counts().head(10).to_string())

    section("9. Année d'acquisition (Acquisition_Year)")
    if "Acquisition_Year" in df.columns:
        acq = df["Acquisition_Year"].dropna()
        print(f"Min : {acq.min():.0f}   Max : {acq.max():.0f}   Médiane : {acq.median():.0f}")
        decade = (acq // 10 * 10).astype(int)
        print("\nRépartition par décennie d'acquisition (top 10) :")
        print(decade.value_counts().sort_index(ascending=False).head(10).to_string())

    section("10. Pays d'origine des œuvres (Piece_Country)")
    if "Piece_Country" in df.columns:
        print(f"Taux de complétude : {(1 - df['Piece_Country'].isna().mean())*100:.1f}%")
        print("\nTop 10 pays :")
        print(df["Piece_Country"].value_counts().head(10).to_string())

    print("\nFin de l'analyse.")


if __name__ == "__main__":
    main()
