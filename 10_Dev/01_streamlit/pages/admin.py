#
# admin.py : page d'administration - lance les scripts d'analyse
# et affiche leur sortie (texte + graphiques) directement dans l'application,
# graphique par graphique, juste après le texte du modèle qui l'a produit.
#
# 2 boîtes de sélection distinctes :
#   1) Survey (MET_Survey_v0_4.csv, le fichier le plus riche) -> boîte dédiée,
#      placée en premier, avec 3 modes : 'Analyse descriptive' (analyse_survey.py),
#      'Analyse Machine Learning' (analyse_ml.py), 'KPIs A/B Test' (analyse_ab_test.py).
#   2) Référentiels (v0_4-MetObjects.xlsx, projetMET_Evt.xlsx) -> analyse descriptive simple.
#

import os
import re
import sys
import subprocess
import streamlit as st
from PIL import Image

st.title("Admin — Analyses")

# Le script est dans .../10_Dev/01_streamlit/pages/admin.py
# Les scripts d'analyse sont dans .../10_Dev/03 - Analyse des données/
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "..", "03 - Analyse des données"))

# Facteur de réduction d'affichage des graphiques (la taille du fichier PNG
# reste inchangée/nette ; seule la taille affichée dans la page est ajustée).
IMAGE_SCALE = 2 / 3

FIG_MARKER = re.compile(r"^\[graphique enregistré\]\s*(.+\.png)\s*$")


def lancer_et_afficher(script_path, timeout=180):
    """Lance le script et affiche sa sortie texte, en insérant chaque graphique
    juste après le bloc de texte qui l'a précédé (au lieu de tout regrouper à
    la fin) — repéré via les lignes '[graphique enregistré] chemin.png'."""
    if not os.path.isfile(script_path):
        st.error(f"Script introuvable : {script_path}")
        return

    with st.spinner("Analyse en cours..."):
        result = subprocess.run(
            [sys.executable, script_path], capture_output=True, timeout=timeout,
            encoding="utf-8", errors="replace",
        )

    if result.returncode != 0:
        st.error("Le script a rencontré une erreur :")
        st.code(result.stderr, language="text")
        return

    st.success("Analyse terminée.")

    buffer_lines = []
    for line in result.stdout.splitlines():
        m = FIG_MARKER.match(line.strip())
        if m:
            if buffer_lines:
                st.code("\n".join(buffer_lines), language="text")
                buffer_lines = []
            img_path = m.group(1)
            if os.path.isfile(img_path):
                w, h = Image.open(img_path).size
                st.image(img_path, width=max(1, int(w * IMAGE_SCALE)))
            else:
                st.warning(f"Graphique introuvable : {img_path}")
        else:
            buffer_lines.append(line)

    if buffer_lines:
        st.code("\n".join(buffer_lines), language="text")


# --------------------------------------------------------------------
# 1. Survey — boîte dédiée (fichier le plus riche), en premier, 3 modes
# --------------------------------------------------------------------
st.header("1. Analyse des choix de modèles ML")
st.write("Le fichier de faits, le plus riche des 3. Trois modes d'analyse disponibles.")

SCRIPTS_SURVEY = {
    "Analyse descriptive": "analyse_survey.py",
    "Analyse Machine Learning": "analyse_ml.py",
    "KPIs A/B Test (moteur de recommandation)": "analyse_ab_test.py",
}

col_survey, _ = st.columns([1, 2])
choix_survey = col_survey.selectbox("Mode d'analyse", list(SCRIPTS_SURVEY.keys()), key="select_survey")

if st.button("Lancer l'analyse", key="btn_survey"):
    lancer_et_afficher(os.path.join(SCRIPTS_DIR, SCRIPTS_SURVEY[choix_survey]))

st.divider()

# --------------------------------------------------------------------
# 2. Référentiels
# --------------------------------------------------------------------
st.header("2. Référentiels")
st.write("Analyse descriptive simple des 2 fichiers de référence.")

SCRIPTS_REF = {
    "Référentiel des œuvres (v0_4-MetObjects.xlsx)": "analyse_metobjects.py",
    "Référentiel des offres (projetMET_Evt.xlsx)": "analyse_evt.py",
}

col_ref, _ = st.columns([1, 2])
choix_ref = col_ref.selectbox("Référentiel à analyser", list(SCRIPTS_REF.keys()), key="select_ref")

if st.button("Lancer l'analyse", key="btn_ref"):
    lancer_et_afficher(os.path.join(SCRIPTS_DIR, SCRIPTS_REF[choix_ref]))
