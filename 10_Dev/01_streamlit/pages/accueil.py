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

st.title("Metropolitan Museum of Art")
st.write("Recherche dans la collection du MET")

departments = ["Tous"] + sorted(df["Department"].dropna().unique().tolist())

col1, col2, col3 = st.columns(3)
department = col1.selectbox("Departments", departments)

# Le Department choisi restreint les options proposées pour les 2 autres filtres
dept_filtered = df if department == "Tous" else df[df["Department"] == department]

classes = ["Tous"] + sorted(dept_filtered["Class_level_ 1"].dropna().unique().tolist())
cultures = ["Tous"] + sorted(dept_filtered["Culture"].dropna().unique().tolist())

class_level = col2.selectbox("Type d'oeuvres", classes)
culture = col3.selectbox("Culture", cultures)

filtered = dept_filtered.copy()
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
