#
# acceuil.py : présentation des chiffres
#

import streamlit as st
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

filtered = filtered.head(5).reset_index(drop=True)
n = len(filtered)

st.write(f"{n} résultat(s) affiché(s)")

if n == 0:
    st.write("Aucune œuvre trouvée pour ces critères.")
else:
    utils.apply_photo_frame_style()
    st.markdown('<div class="photo-frame">', unsafe_allow_html=True)
    cols = st.columns(n)
    for i, col in enumerate(cols):
        row = filtered.iloc[i]
        image_url = utils.get_primary_image(row["Object_ID"])
        if image_url:
            col.image(image_url, caption=row["Objec_ Name"], width=150)
        else:
            col.write("Pas d'image")
    st.markdown('</div>', unsafe_allow_html=True)