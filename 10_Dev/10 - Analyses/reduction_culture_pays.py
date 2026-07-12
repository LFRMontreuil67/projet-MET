"""
Réduction des colonnes Culture et Piece_Country
------------------------------------------------
Objectif : simplifier les listes déroulantes de l'appli Streamlit en réduisant
le nombre de valeurs uniques dans 'Culture' et 'Piece_Country'.

Étape 1 : ne garder que la 1ère référence quand plusieurs valeurs sont
          concaténées dans une même cellule.
          - Culture       -> séparateur virgule ","   ex: "West Bengal, Calcutta, Kalighat" -> "West Bengal"
          - Piece_Country -> séparateur pipe    "|"   ex: "Canada|United States"           -> "Canada"

Étape 2 : ne garder que les 30 valeurs les plus pertinentes, le reste devient "Autre".
          - Culture       -> classement par nombre de lignes AVEC Object_URL défini
                             (priorité aux cultures bien pourvues en images/liens exploitables)
          - Piece_Country -> classement par simple fréquence (moins critique, les frontières
                             ayant pu évoluer, pas besoin d'une logique plus fine)

Les valeurs vides (NaN) ne sont jamais transformées en "Autre" : elles restent NaN.
"""

import pandas as pd

INPUT_PATH = "/mnt/user-data/uploads/v0_4-MetObjects.xlsx"
OUTPUT_PATH = "/mnt/user-data/outputs/v0_4-MetObjects_reduced.xlsx"
TOP_N = 30

df = pd.read_excel(INPUT_PATH)

# ------------------------------------------------------------------
# ÉTAPE 1 — Ne garder que la première référence par cellule
# ------------------------------------------------------------------

# Culture : séparateur virgule
df["Culture"] = df["Culture"].apply(
    lambda x: x.split(",")[0].strip() if pd.notna(x) else x
)

# Piece_Country : séparateur pipe
df["Piece_Country"] = df["Piece_Country"].apply(
    lambda x: x.split("|")[0].strip() if pd.notna(x) else x
)

# ------------------------------------------------------------------
# ÉTAPE 2 — Regroupement Top N + "Autre"
# ------------------------------------------------------------------

# --- Culture : Top N par nombre de lignes avec Object_URL défini ---
culture_ranking = (
    df.groupby("Culture")
    .agg(with_url=("Object_URL", lambda s: s.notna().sum()))
    .sort_values("with_url", ascending=False)
)
top_cultures = set(culture_ranking.head(TOP_N).index)

df["Culture"] = df["Culture"].apply(
    lambda x: x if pd.isna(x) or x in top_cultures else "Autre"
)

# --- Piece_Country : Top N par simple fréquence ---
top_countries = set(df["Piece_Country"].value_counts().head(TOP_N).index)

df["Piece_Country"] = df["Piece_Country"].apply(
    lambda x: x if pd.isna(x) or x in top_countries else "Autre"
)

# ------------------------------------------------------------------
# Export
# ------------------------------------------------------------------
df.to_excel(OUTPUT_PATH, index=False)

print(f"Culture       : {len(top_cultures)} valeurs conservées + Autre")
print(f"Piece_Country : {len(top_countries)} valeurs conservées + Autre")
print(f"Fichier exporté vers : {OUTPUT_PATH}")
