#
# album.py : les recherches
#
import streamlit as st
import pandas as pd
import html
from utils import utils

df = st.session_state.df  # réutilise les données déjà chargées par projMET.py

st.title("Bienvenue dans l'album")
st.write("Voici quelques photos")

st.divider()
dept_names = list(utils.DEPARTMENTS.keys())
choice = st.selectbox("Explorer un département", ["—"] + dept_names)

if choice != "—":
    slug = utils.DEPARTMENTS[choice]
    env_relative_dir = st.session_state.env_relative_dir
    target_path = f"{env_relative_dir}/pages/album/{slug}.py"
    st.switch_page(target_path)

st.divider()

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
# ... reste inchangé