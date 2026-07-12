"""
Réduction et nettoyage des colonnes texte de v0.4-MetObjects.xlsx
------------------------------------------------------------------
Objectif : simplifier les colonnes utilisées dans les filtres/affichages de
l'appli Streamlit, en réduisant leur cardinalité et leur longueur.

1) Culture
   - Ne garder que la 1ère référence quand plusieurs valeurs sont séparées
     par une virgule.        ex: "West Bengal, Calcutta, Kalighat" -> "West Bengal"
   - Ne garder que les TOP_N valeurs les mieux pourvues en Object_URL défini
     (priorité aux cultures exploitables dans l'appli), le reste -> "Autre".

2) Piece_Country
   - Retirer les parenthèses et leur contenu, où qu'elles soient dans la
     chaîne.                  ex: "Egypt possibly (modern)" -> "Egypt possibly"
   - Ne garder que la 1ère référence quand plusieurs valeurs sont séparées
     par un pipe "|".         ex: "Canada|United States" -> "Canada"
   - Ne garder que les TOP_N valeurs les plus fréquentes (moins critique que
     pour Culture, les frontières ayant pu évoluer), le reste -> "Autre".

3) Desc_Artiste, Artist_Name, Objec_ Name
   - Couper à la partie gauche du 1er séparateur rencontré parmi "(", "|", ",".
   - Si le résultat est encore trop long, tronquer à MAX_LEN caractères.

Les valeurs vides (NaN) ne sont jamais transformées : elles restent NaN.

NB : la suppression des lignes sans Object_URL n'a volontairement PAS été
appliquée ici : elle ferait chuter la part d'"Islamic Art" de 14.9% à 2.1%
et surreprésenterait "Photographs" (19.8% -> 31.8%), ce qui casserait la
représentativité du dataset. Le cas "pas d'image" reste géré côté appli.
"""

import re
import pandas as pd

INPUT_PATH = "/mnt/user-data/uploads/v0_4-MetObjects.xlsx"
OUTPUT_PATH = "/mnt/user-data/outputs/v0_4-MetObjects_reduced.xlsx"
TOP_N = 30
MAX_LEN = 30

df = pd.read_excel(INPUT_PATH)

# ------------------------------------------------------------------
# Culture : 1ère référence (virgule) + Top N par Object_URL défini
# ------------------------------------------------------------------
df["Culture"] = df["Culture"].apply(
    lambda x: x.split(",")[0].strip() if pd.notna(x) else x
)

culture_ranking = (
    df.groupby("Culture")
    .agg(with_url=("Object_URL", lambda s: s.notna().sum()))
    .sort_values("with_url", ascending=False)
)
top_cultures = set(culture_ranking.head(TOP_N).index)

df["Culture"] = df["Culture"].apply(
    lambda x: x if pd.isna(x) or x in top_cultures else "Autre"
)

# ------------------------------------------------------------------
# Piece_Country : retrait des parenthèses + 1ère référence (pipe) + Top N
# ------------------------------------------------------------------
def clean_country(x):
    if pd.isna(x):
        return x
    x = re.sub(r"\s*\([^)]*\)", "", str(x))   # retire "(...)" où qu'elles soient
    x = x.split("|")[0].strip()
    return x

df["Piece_Country"] = df["Piece_Country"].apply(clean_country)

top_countries = set(df["Piece_Country"].value_counts().head(TOP_N).index)
df["Piece_Country"] = df["Piece_Country"].apply(
    lambda x: x if pd.isna(x) or x in top_countries else "Autre"
)

# ------------------------------------------------------------------
# Desc_Artiste / Artist_Name / Objec_ Name :
# partie gauche du 1er séparateur parmi "(", "|", "," + troncature à MAX_LEN
# ------------------------------------------------------------------
def truncate_left(x, max_len=MAX_LEN):
    if pd.isna(x):
        return x
    x = str(x)
    positions = [x.find(sep) for sep in ("(", "|", ",") if sep in x]
    if positions:
        x = x[: min(positions)]
    x = x.strip()
    if len(x) > max_len:
        x = x[:max_len].strip()
    return x

for col in ["Desc_Artiste", "Artist_Name", "Objec_ Name"]:
    df[col] = df[col].apply(truncate_left)

# ------------------------------------------------------------------
# Export
# ------------------------------------------------------------------
df.to_excel(OUTPUT_PATH, index=False)

print(f"Culture       : {len(top_cultures)} valeurs conservées + Autre")
print(f"Piece_Country : {len(top_countries)} valeurs conservées + Autre")
print(f"Desc_Artiste / Artist_Name / Objec_ Name : longueur max {MAX_LEN}")
print(f"Fichier exporté vers : {OUTPUT_PATH}")
