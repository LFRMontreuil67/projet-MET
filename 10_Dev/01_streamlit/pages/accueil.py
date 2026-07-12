#
# acceuil.py : présentation des chiffres
#

import streamlit as st
import pandas as pd
from utils import utils

# with st.sidebar:
#     st.write(f"Bienvenue !")
#     st.page_link("pages/accueil.py", label="Accueil")
#     st.page_link("pages/album.py", label="Album")

df = st.session_state.df

st.title("Bienvenue sur ma page d'accueil !")
st.write("Recherche dans la collection du MET")

departments = ["Tous"] + sorted(df["Department"].dropna().unique().tolist())
classes = ["Tous"] + sorted(df["Class_level_ 1"].dropna().unique().tolist())
cultures = ["Tous"] + sorted(df["Culture"].dropna().unique().tolist())

col1, col2, col3 = st.columns(3)
department = col1.selectbox("Department", departments)
class_level = col2.selectbox("Class_level_1", classes)
culture = col3.selectbox("Culture", cultures)

filtered = df.copy()
if department != "Tous":
    filtered = filtered[filtered["Department"] == department]
if class_level != "Tous":
    filtered = filtered[filtered["Class_level_ 1"] == class_level]
if culture != "Tous":
    filtered = filtered[filtered["Culture"] == culture]

filtered = filtered.head(4).reset_index(drop=True)
n = len(filtered)

st.write(f"{n} résultat(s) affiché(s)")

if n == 0:
    st.write("Aucune œuvre trouvée pour ces critères.")
else:
    import html

    utils.apply_photo_frame_style()

    cards = []
    for i in range(n):
        row = filtered.iloc[i]
        image_url = utils.get_primary_image(row["Object_ID"])
        caption = html.escape(str(row["Objec_ Name"]))
        medium = html.escape(utils.truncate_medium(row["Medium"])) if pd.notna(row["Medium"]) else ""
        artist = html.escape(utils.truncate_medium(row["Artist_Name"])) if pd.notna(row["Artist_Name"]) else ""
        if image_url:
            cards.append(
                f'<div><img src="{image_url}" /><p class="caption">{caption}</p>'
                f'<p class="medium">{medium}</p><p class="author">{artist}</p></div>'
            )
        else:
            cards.append(
                f'<div><p>Pas d\'image</p><p class="caption">{caption}</p>'
                f'<p class="medium">{medium}</p><p class="author">{artist}</p></div>'
            )

    gallery_html = '<div class="photo-frame">' + "".join(cards) + "</div>"
    st.markdown(gallery_html, unsafe_allow_html=True)