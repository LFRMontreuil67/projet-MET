#
# album.py : les recherches
#
import streamlit as st
import pandas as pd
import html
from utils import utils

df = utils.load_met_excel("TESTMetObjects.xlsx")

st.title("Bienvenue dans l'album")
st.write("Voici quelques photos")

image_url = utils.get_primary_image("890793")
if image_url:
    st.image(image_url, caption="Album 1", width=100)
else:
    st.write("Pas d'image disponible pour cet objet.")

st.write("Shape : ", df.shape)

# Filtrage
filtered = df[
    (df["Artist_Name"] == "Utagawa, Hiroshige") &
    (df["Culture"] == "Japan") &
    (df["Is Public Domain"] == True)
].head(4).reset_index(drop=True)

st.subheader("Expo - Utagawa, Hiroshige")

n = len(filtered)

if n == 0:
    st.write("Aucune œuvre trouvée pour ces critères.")
else:
    cards = []
    for i in range(n):
        row = filtered.iloc[i]
        image_url = utils.get_primary_image(row["Object_ID"])
        name = html.escape(str(row["Objec_ Name"]))
        if image_url:
            cards.append(
                f'<div style="text-align:center; width:140px;">'
                f'<img src="{image_url}" style="width:140px; height:150px; object-fit:cover; border:2px solid #a8d4f0; border-radius:6px;" />'
                f'<p style="font-size:13px;">{name}</p>'
                f'</div>'
            )
        else:
            cards.append('<div style="text-align:center; width:140px;">Pas d\'image</div>')

    images_html = (
        '<div style="display:flex; flex-wrap:wrap; justify-content:center; gap:16px; background-color:#f0f0f0; padding:20px; border-radius:10px;">'
        + "".join(cards)
        + "</div>"
    )

    st.markdown(images_html, unsafe_allow_html=True)