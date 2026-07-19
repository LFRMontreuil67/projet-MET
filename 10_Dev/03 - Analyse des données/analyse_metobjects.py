"""
Analyse descriptive — v0_4-MetObjects.xlsx (référentiel des œuvres du MET)
============================================================================
Fichier de type REFERENTIEL : une ligne = une œuvre du MET.
Métriques adaptées : volumétrie, taux de complétude, répartitions par
département/culture/classification, mise en avant (Is_Highlight), domaine public.

Usage : python analyse_metobjects.py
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
FILE_PATH = os.path.join(DATA_DIR, "v0_4-MetObjects.xlsx")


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

    section("1. Volumétrie générale")
    pprint(f"Nombre d'œuvres      : {len(df)}")
    pprint(f"Nombre de colonnes   : {df.shape[1]}")
    pprint(f"Colonnes             : {list(df.columns)}")

    section("2. Taux de complétude (valeurs manquantes)")
    completude = (1 - df.isna().mean()).sort_values(ascending=False) * 100
    pprint(completude.round(1).to_string())

    section("3. Répartition par Département")
    dept_counts = df["Department"].value_counts()
    dept_pct = (dept_counts / len(df) * 100).round(1)
    pprint(pd.DataFrame({"Nb_oeuvres": dept_counts, "Part_%": dept_pct}).to_string())

    section("4. Œuvres mises en avant (Is_Highlight)")
    global_rate = df["Is_Highlight"].mean() * 100
    pprint(f"Taux global Is_Highlight = VRAI : {global_rate:.1f}%")
    by_dept = df.groupby("Department")["Is_Highlight"].mean().sort_values(ascending=False) * 100
    pprint("\nTaux Is_Highlight par département :")
    pprint(by_dept.round(1).to_string())

    section("5. Domaine public (Is Public Domain)")
    if "Is Public Domain" in df.columns:
        pd_rate = df["Is Public Domain"].mean() * 100
        pprint(f"Taux global 'Is Public Domain' = VRAI : {pd_rate:.1f}%")

    section("6. Artistes")
    generic = {"unknown", "unidentified", "unidentified artist(s)", "various artists", "anonymous"}
    with_artist = df.dropna(subset=["Artist_Name"]).copy()
    with_artist["artist_clean"] = with_artist["Artist_Name"].astype(str).str.strip()
    real_artists = with_artist[~with_artist["artist_clean"].str.lower().isin(generic)]
    pprint(f"Œuvres sans artiste renseigné      : {df['Artist_Name'].isna().sum()} ({df['Artist_Name'].isna().mean()*100:.1f}%)")
    pprint(f"Artistes distincts (hors génériques) : {real_artists['artist_clean'].nunique()}")
    pprint("\nTop 10 artistes les plus représentés (hors génériques) :")
    pprint(real_artists["artist_clean"].value_counts().head(10).to_string())

    section("7. Classification (Class_level_ 1)")
    if "Class_level_ 1" in df.columns:
        pprint(df["Class_level_ 1"].value_counts().head(10).to_string())

    section("8. Culture")
    if "Culture" in df.columns:
        pprint(f"Cultures distinctes : {df['Culture'].nunique()}")
        pprint("\nTop 10 cultures les plus représentées :")
        pprint(df["Culture"].value_counts().head(10).to_string())

    section("9. Année d'acquisition (Acquisition_Year)")
    if "Acquisition_Year" in df.columns:
        acq = df["Acquisition_Year"].dropna()
        pprint(f"Min : {acq.min():.0f}   Max : {acq.max():.0f}   Médiane : {acq.median():.0f}")
        decade = (acq // 10 * 10).astype(int)
        pprint("\nRépartition par décennie d'acquisition (top 10) :")
        pprint(decade.value_counts().sort_index(ascending=False).head(10).to_string())

    section("10. Pays d'origine des œuvres (Piece_Country)")
    if "Piece_Country" in df.columns:
        pprint(f"Taux de complétude : {(1 - df['Piece_Country'].isna().mean())*100:.1f}%")
        pprint("\nTop 10 pays :")
        pprint(df["Piece_Country"].value_counts().head(10).to_string())

    pprint("\nFin de l'analyse.")


if __name__ == "__main__":
    main()
