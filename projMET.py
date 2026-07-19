import sys
import os
import re
import unicodedata

env = sys.argv[1] if len(sys.argv) > 1 else "dev"

ENV_PATHS = {
    "dev": "10_Dev/01_streamlit",
    "prod": "20_Prod/01_streamlit",
}

ENV_DATA_FILES = {
    "dev": "dev_MetObjects.xlsx",
    "prod": "TESTMetObjects.xlsx",
}

ENV_IMG_DIRS = {
    "dev": "10_Dev/00_img",
    "prod": "20_Prod/00_img",
}

if env not in ENV_PATHS:
    raise ValueError(f"Environnement inconnu : {env}. Utilise 'dev' ou 'prod'.")

base_dir = os.path.dirname(os.path.abspath(__file__))
env_dir = os.path.join(base_dir, ENV_PATHS[env])
data_dir = os.path.join(base_dir, "09_Data")
data_file = os.path.join(data_dir, ENV_DATA_FILES[env])
img_dir = os.path.join(base_dir, ENV_IMG_DIRS[env])
entree_image_path = os.path.join(img_dir, "MET_Entree_principale.png")
left_image_path = os.path.join(img_dir, "Entete_left_side.png")
right_image_path = os.path.join(img_dir, "Entete_right_side.png")

sys.path.append(env_dir)

import streamlit as st

st.set_page_config(layout="wide")

from utils import utils

if "df" not in st.session_state:
    st.session_state.df = utils.load_met_excel(data_file)

events_file = os.path.join(data_dir, "projetMET_Evt.xlsx")
if "events_df" not in st.session_state:
    st.session_state.events_df = utils.load_events_excel(events_file)

survey_file = os.path.join(data_dir, "MET_Survey_v0_4.csv")
if "survey_df" not in st.session_state:
    st.session_state.survey_df = utils.load_survey_csv(survey_file)

if "ab_log_file" not in st.session_state:
    st.session_state.ab_log_file = os.path.join(data_dir, "ab_test_log.csv")

if "env_relative_dir" not in st.session_state:
    st.session_state.env_relative_dir = ENV_PATHS[env]

pages_dir = os.path.join(env_dir, "pages")
album_dir = os.path.join(pages_dir, "album")

accueil_page = os.path.join(pages_dir, "accueil.py")
album_page = os.path.join(pages_dir, "album.py")

# Une page par département, dans pages/album/ (slug -> titre affiché)
DEPARTMENT_FILES = [
    ("arts_of_africa.py", "Arts of Africa"),
    ("asian_art.py", "Asian Art"),
    ("european_paintings.py", "European Paintings"),
    ("islamic_art.py", "Islamic Art"),
    ("modern_art.py", "Modern Art"),
    ("photographs.py", "Photographs"),
    ("the_american_wing.py", "The American Wing"),
]

department_pages = [
    st.Page(os.path.join(album_dir, filename), title=title)
    for filename, title in DEPARTMENT_FILES
]

acquisitions_dir = os.path.join(pages_dir, "nouvelles_acquisitions")
acquisitions_pages = [
    st.Page(os.path.join(acquisitions_dir, "2025.py"), title="Nouvelles acquisitions 2025"),
    st.Page(os.path.join(acquisitions_dir, "2026.py"), title="Nouvelles acquisitions 2026"),
]

expo_rows = st.session_state.events_df[
    st.session_state.events_df["Type"] == "Exposition temporaire"
].reset_index(drop=True)
rencontre_rows = st.session_state.events_df[
    st.session_state.events_df["Type"] == "Evènements"
].reset_index(drop=True)

def slugify(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[\s-]+", "_", text)

def make_event_page(row_dict):
    def _page():
        utils.render_single_event(row_dict)
    return _page

expo_pages = [
    st.Page(make_event_page(row.to_dict()), title=str(row["Thèmatique"]), url_path=f"expo_{slugify(row['Thèmatique'])}")
    for _, row in expo_rows.iterrows()
]
rencontre_pages = [
    st.Page(make_event_page(row.to_dict()), title=str(row["Thèmatique"]), url_path=f"rencontre_{slugify(row['Thèmatique'])}")
    for _, row in rencontre_rows.iterrows()
]

admin_page = os.path.join(pages_dir, "admin.py")
expo_landing_page = os.path.join(pages_dir, "expositions_temporaires.py")
evt_landing_page = os.path.join(pages_dir, "evenements.py")
executive_summary_page = os.path.join(pages_dir, "executive_summary.py")
procedures_exploitation_page = os.path.join(pages_dir, "procedures_exploitation.py")

pg = st.navigation({
    "Accueil": [
        st.Page(accueil_page, title="Accueil"),
        st.Page(executive_summary_page, title="Executive Summary"),
        st.Page(admin_page, title="Admin"),
        st.Page(procedures_exploitation_page, title="Procédures d'exploitation"),
    ],
    "Album": [st.Page(album_page, title="Toutes recherches")] + department_pages,
    "Nouvelles Acquisitions": acquisitions_pages,
    "Expositions Temporaires": [st.Page(expo_landing_page, title="Découvrir")] + expo_pages,
    "Evènements": [st.Page(evt_landing_page, title="Découvrir")] + rencontre_pages,
}, position="top")

utils.style_top_nav()
utils.render_entree_image(entree_image_path, left_image_path, right_image_path)

pg.run()
