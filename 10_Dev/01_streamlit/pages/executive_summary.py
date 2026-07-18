#
# executive_summary.py : synthèse du projet Projet MET à destination d'un public
# non-technique (jury, direction) — processus, initialisation, recherche du
# meilleur modèle ML, pertinence des choix effectués.
#

import streamlit as st
import pandas as pd

st.title("Executive Summary — Projet MET")
st.caption("Synthèse du projet : démarche, données, choix Machine Learning et résultats.")

survey_df = st.session_state.get("survey_df")
events_df = st.session_state.get("events_df")
met_df = st.session_state.get("df")

# ============================================================================
# 1. Contexte et objectif métier
# ============================================================================
st.header("1. Contexte et objectif métier")
st.markdown("""
Le Metropolitan Museum of Art collecte, à chaque visite, un court questionnaire déclaratif
(département visité, avis, objet de la visite, profil, email facultatif). L'ambition du
projet est de transformer cette matière brute en un **véritable outil de fidélisation** :

- **Identifier** les visiteurs les plus assidus (comportement proche du profil « Initié »),
  au-delà de la simple déclaration du visiteur.
- **Leur proposer**, une fois reconnus sur le site, un programme de fidélité à 3 paliers
  (Newsletter / Gold / Platinium), avec des offres dédiées (Expositions Temporaires,
  Évènements).
- **Encourager la découverte** des collections non-occidentales (Arts of Africa, Asian Art),
  volontairement mises en avant dans la stratégie de croissance des offres.
""")

if survey_df is not None:
    n_survey = len(survey_df)
    n_email = (survey_df["Email"] != "").sum()
    n_initie = (survey_df["Profil"] == "Initié").sum()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Réponses au Survey", f"{n_survey:,}".replace(",", " "))
    c2.metric("Emails collectés", f"{n_email:,}".replace(",", " "), f"{n_email/n_survey:.0%}")
    c3.metric("Profil « Initié »", f"{n_initie:,}".replace(",", " "), f"{n_initie/n_survey:.0%}")
    if events_df is not None:
        c4.metric("Offres de fidélité", len(events_df))

st.divider()

# ============================================================================
# 2. Démarche en 3 actes
# ============================================================================
st.header("2. Démarche : un story telling en 3 actes")
st.markdown("""
| Acte | Nom | Ce qui s'y passe |
|---|---|---|
| **1** | **Collecte** | Le Survey capte, à chaque visite, des données déclaratives (déjà en place). |
| **2** | **Compilation** | Un modèle ML déduit une probabilité d'engagement culturel à partir du **comportement observable** (avis, département, objet de visite...) — plutôt que de relire tel quel le profil déclaré. |
| **3** | **Proposition** | Si l'email saisi sur le site est reconnu, le score oriente 3 choix (Newsletter / Gold / Platinium), le plus pertinent étant mis en avant — sans jamais retirer le libre choix du visiteur. |
""")
st.info("C'est cette bascule de l'acte 2 — remplacer une donnée déclarative par un score "
        "appris — qui constitue le cœur de l'apport Machine Learning du projet.")

st.divider()

# ============================================================================
# 3. Initialisation du projet
# ============================================================================
st.header("3. Initialisation : construire un socle de données fiable")
st.markdown("""
Le projet s'appuie sur **3 sources de données**, dont la cohérence mutuelle a été vérifiée
explicitement avant toute exploitation :

- **Référentiel des œuvres** (`v0_4-MetObjects.xlsx`, ~102 000 œuvres réelles du MET) — sert
  de socle pour les galeries, les recommandations d'œuvres, et la liste d'artistes.
- **Référentiel des offres** (`projetMET_Evt.xlsx`, 14 offres) — Expositions Temporaires et
  Évènements, répartis en 3 niveaux (Standard / Gold / Platinium).
- **Fichier de faits** (`MET_Survey_v0_4.csv`, données synthétiques) — généré à partir d'un
  prompt versionné (v0.4), avec des corrélations **volontairement injectées et documentées**
  (âge ↔ origine, profil ↔ département, profil ↔ avis...), pour permettre ensuite de vérifier
  que les modèles ML retrouvent bien ces signaux.
""")

st.markdown("**Points de rigueur appliqués dès l'initialisation :**")
st.markdown("""
- Alignement du référentiel des œuvres sur l'objectif de l'étude, avec une attention
  particulière à l'uniformisation de la représentation entre départements — notamment ceux
  d'une grande diversité et spécificité culturelle comme **Arts of Africa** et **Asian Art**,
  pour que chaque département dispose d'un jeu d'artistes équitablement représentatif.
- Liste d'artistes reconstruite depuis le référentiel réel (60 par département, favorisant
  les œuvres mises en avant par le MET), pour garantir que chaque œuvre recommandée existe
  réellement.
- Volume porté de 1176 à **5000 réponses**, pour donner davantage de matière aux modèles.
""")

st.divider()

# ============================================================================
# 4. Recherche du meilleur modèle ML — démarche honnête
# ============================================================================
st.header("4. Recherche du meilleur modèle ML")
st.markdown("""
Le principe directeur a été de **mesurer avant d'affirmer**, et de documenter les limites
plutôt que de les masquer — y compris quand un résultat n'était pas celui espéré.
""")

st.subheader("Ce qui a été testé, et ce que ça donne aujourd'hui (5000 lignes)")

col_a, col_b = st.columns(2)
with col_a:
    st.markdown("**Régression logistique — prédire l'Avis**")
    st.metric("Accuracy (vs baseline)", "56,1 %", "baseline 56,5 %")
    st.metric("F1-score macro", "0,300")
    st.caption("Signal faible sur l'Avis global : la classe « Moyen » reste difficile à isoler "
               "avec un modèle simple — limite assumée, pas cachée.")
with col_b:
    st.markdown("**Arbre de décision — prédire le profil « Initié »**")
    st.metric("Accuracy (vs baseline)", "81,3 %", "baseline 79,5 %")
    st.metric("ROC-AUC", "0,756")
    st.caption("Signal réel et net (ROC-AUC très supérieur à 0,5) : c'est ce modèle qui alimente "
               "le moteur de recommandation en production.")

st.markdown("**Clustering K-means — segmentation des visiteurs**")
st.write(
    "Silhouette score mesuré : **0,100** (proche de 0). Diagnostic assumé : le K-means, basé "
    "sur des variables catégorielles encodées, se structure surtout autour de l'Objet de la "
    "visite plutôt que du Profil réel — limite documentée et expliquée (K-means, en distance "
    "euclidienne, n'est pas conçu pour ce type de données). La classification supervisée "
    "reste donc l'outil retenu pour identifier les visiteurs assidus, pas le clustering."
)

st.divider()

# ============================================================================
# 5. Pertinence des choix techniques
# ============================================================================
st.header("5. Pertinence des choix : pourquoi ces méthodes, pas d'autres")
st.markdown("""
| Choix | Justification |
|---|---|
| Régression logistique / arbre de décision, **pas** de random forest ou gradient boosting | Volume modeste (5000 lignes), lisibilité pour la restitution : chaque règle du modèle s'explique en une phrase. |
| K-means, **pas** de clustering hiérarchique ou DBSCAN | Méthode la plus enseignée et la plus simple à justifier — ses limites, une fois constatées, sont documentées plutôt que remplacées par un modèle plus complexe. |
| TF-IDF, **pas** d'embeddings ni de modèle de langage | Besoin réel : extraire des mots-clés, pas comprendre le sens fin du texte. |
| Scoring par règles pour le moteur de recommandation, **pas** de filtrage collaboratif | Une ligne de survey = une visite ponctuelle, sans historique répété par utilisateur : le filtrage collaboratif ne s'applique pas à cette donnée. |
""")
st.caption("Aucun modèle « boîte noire » n'a été utilisé : chaque décision du système peut "
           "être expliquée à un non-technicien, ce qui était un objectif du projet autant "
           "qu'une contrainte pédagogique du bootcamp.")

st.divider()

# ============================================================================
# 6. Le moteur de recommandation en production
# ============================================================================
st.header("6. Le moteur de recommandation, aujourd'hui en fonctionnement")
st.markdown("""
- **Modèle v1** (démarrage à froid) entraîné sur le profil déclaré du Survey, actif dès le
  premier lancement de l'application.
- **Bascule automatique vers un modèle v2**, réentraîné sur le **comportement réel** observé
  sur le site (choix effectivement cliqués), dès que le volume d'interactions le permet —
  sans aucune action manuelle, à chaque redémarrage de l'application.
- **Protocole de test A/B intégré** : un groupe « Modèle » (proposition pilotée par le score)
  comparé à un groupe « Témoin » (proposition neutre), avec un test statistique du Chi² pour
  valider si l'effet observé est significatif — pas juste une impression visuelle.
- **Robustesse opérationnelle** : journal persistant sur disque (survit aux redémarrages),
  tolérant aux erreurs (fichier temporairement verrouillé, absence de données), encodage
  UTF-8 propre pour l'exploitation dans Excel.
""")

st.divider()

# ============================================================================
# 7. Prochaines étapes
# ============================================================================
st.header("7. Prochaines étapes")
st.markdown("""
1. **Marketing des offres** : renforcer la présentation et le storytelling des offres Gold
   et Platinium.
2. **Restitution ML encore plus démonstrative** : enrichir les visualisations pédagogiques
   pour la présentation finale.
3. **Documentation** : consolider le prompt de génération (v0.4 → v0.5) avec le story telling
   en 3 actes, le protocole de test A/B, et la mécanique de bascule v1 → v2.
4. **Validation réelle** : accumuler des interactions réelles (ou simulées) jusqu'à obtenir un
   écart statistiquement significatif entre les groupes Modèle et Témoin.
""")

st.caption(
    "Chiffres de la section 4 mesurés via analyse_ml.py sur MET_Survey_v0_4.csv (5000 lignes). "
    "Relancer ce script depuis Admin pour obtenir une mesure à jour si les données évoluent."
)
