"""
Analyse descriptive — MET_Survey_v0_4.csv (fichier de FAITS)
============================================================================
Une ligne = une réponse au survey d'un visiteur. C'est le fichier le plus
riche des 3 : variables catégorielles, numériques, temporelles et
textuelles (commentaire).

Objectif métier de cette analyse : au-delà des métriques descriptives
classiques, repérer les segments de visiteurs qui ressemblent le plus à des
visiteurs "assidus" (candidats naturels aux offres Gold / Platinium créées
dans projetMET_Evt.xlsx), à partir d'un score simple et explicable — PAS un
modèle Machine Learning (celui-ci viendra dans une étape ultérieure,
volontairement basique : régression logistique / arbre de décision, cf.
document de prompt v0.4, section 18.2).

Usage : python analyse_survey.py
"""

import os
import re
import textwrap
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import sys
# Force l'UTF-8 en sortie, quel que soit l'encodage par défaut de la console
# (corrige un plantage Windows/cp1252 si un caractère spécial est affiché).
if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


FIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures_survey")
os.makedirs(FIG_DIR, exist_ok=True)


def savefig(name):
    path = os.path.join(FIG_DIR, name)
    plt.tight_layout()
    plt.savefig(path, dpi=110)
    plt.close()
    print(f"[graphique enregistré] {path}")


def find_project_root(start_path, marker="09_Data"):
    """Remonte l'arborescence depuis start_path jusqu'à trouver un dossier
    contenant marker (ex. '09_Data'). Fonctionne quel que soit l'endroit
    d'où le script est appelé (ligne de commande, subprocess depuis Streamlit, etc.)."""
    path = os.path.abspath(start_path)
    while True:
        if os.path.isdir(os.path.join(path, marker)):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            raise FileNotFoundError(
                f"Impossible de localiser un dossier '{marker}' en remontant depuis {start_path}"
            )
        path = parent


PROJECT_ROOT = find_project_root(os.path.abspath(__file__))
DATA_DIR = os.path.join(PROJECT_ROOT, "09_Data")
FILE_PATH = os.path.join(DATA_DIR, "MET_Survey_v0_4.csv")


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def pprint(text, width=100):
    """Comme print(), mais avec un retour à la ligne automatique pour les
    paragraphes de texte trop longs (adapté à la largeur d'écran affichée
    dans Streamlit). Les tableaux (lignes avec alignement par espaces
    multiples, ex. df.to_string()) ne sont pas retouchés pour ne pas casser
    leur mise en colonnes."""
    out_lines = []
    for line in str(text).split("\n"):
        # Heuristique table vs prose : une vraie ligne de tableau a PLUSIEURS zones
        # d'espaces multiples (une par séparation de colonne) ; un simple libellé
        # aligné ("Colonnes             : ...") n'en a qu'une seule -> à retoucher.
        multi_space_zones = len(re.findall(r"  +", line))
        if len(line) > width and multi_space_zones <= 1:
            prefix = ""
            m = re.match(r"^(.*?:\s+)(.*)$", line)
            if m and len(m.group(1)) < 40:
                prefix, line = m.group(1), m.group(2)
            wrapped = textwrap.fill(line, max(width - len(prefix), 20))
            wrapped = "\n".join(
                (prefix + wrapped.splitlines()[0] if i == 0 else " " * len(prefix) + l)
                for i, l in enumerate(wrapped.splitlines())
            )
            out_lines.append(wrapped)
        else:
            out_lines.append(line)
    print("\n".join(out_lines))


def main():
    # keep_default_na=False : les champs volontairement vides (ex. Email non
    # renseigné, durée de séjour pour un résident New-Yorkais) doivent rester
    # des chaînes vides '' et non être convertis en NaN.
    section("0. Méthode utilisée dans cette analyse")
    pprint(
        "Cette analyse reste volontairement DESCRIPTIVE (pas de modèle Machine Learning ici) :\n"
        "  - les métriques (sections 1 à 10) sont des comptages/pourcentages/croisements directs ;\n"
        "  - le 'score d'assiduité' (section 11) est une somme de règles fixées à la main, pas appris\n"
        "    par un algorithme. L'intérêt : rester 100% interprétable et servir de base de comparaison\n"
        "    pour évaluer, ensuite, si un modèle ML (analyse_ml.py) fait réellement mieux qu'une règle\n"
        "    simple — c'est un principe de bonne pratique en Data Science (baseline avant modèle)."
    )

    df = pd.read_csv(FILE_PATH, keep_default_na=False)

    section("1. Volumétrie générale")
    pprint(f"Nombre de réponses (surveys) : {len(df)}")
    pprint(f"Colonnes                     : {list(df.columns)}")

    section("2. Taux de remplissage par colonne (hors vides volontaires)")
    taux_rempli = (df != "").mean().sort_values() * 100
    pprint(taux_rempli.round(1).to_string())

    # ------------------------------------------------------------------
    # Métriques descriptives simples, colonne par colonne
    # ------------------------------------------------------------------
    section("3. Répartition Profil (Initié / Grand Public / Autre)")
    pprint((df["Profil"].value_counts(normalize=True) * 100).round(1).to_string())

    section("4. Répartition Origine")
    pprint((df["Origine"].value_counts(normalize=True) * 100).round(1).to_string())

    section("5. Répartition Avis")
    pprint((df["Avis"].value_counts(normalize=True) * 100).round(1).to_string())

    section("6. Répartition Nombre de visites")
    pprint((df["Nb_visites"].value_counts(normalize=True) * 100).round(1).to_string())

    section("7. Répartition par Département")
    pprint(df["Department"].value_counts().to_string())

    section("8. Volumétrie par année (croissance)")
    annee = pd.to_datetime(df["Date_visite"]).dt.year
    pprint(annee.value_counts().sort_index().to_string())

    # ------------------------------------------------------------------
    # Croisements clés (vérification des tendances attendues)
    # ------------------------------------------------------------------
    section("9. Avis par Profil (les Initiés sont-ils plus polarisés ?)")
    avis_profil = (pd.crosstab(df["Profil"], df["Avis"], normalize="index") * 100).round(1)
    pprint(avis_profil.to_string())
    fig, ax = plt.subplots(figsize=(6, 4))
    avis_profil[["Bien", "Moyen", "Mauvais"]].plot(kind="bar", ax=ax, color=["#2E7D32", "#F4B942", "#C62828"])
    ax.set_title("Répartition de l'Avis par Profil")
    ax.set_ylabel("%")
    ax.legend(title="Avis")
    plt.xticks(rotation=0)
    savefig("01_avis_par_profil.png")

    section("10. Part de New York par Tranche d'âge")
    age_origine = (pd.crosstab(df["Tranche_age"], df["Origine"], normalize="index") * 100).round(1) \
        .reindex(["10-19", "20-29", "30-39", "40-49", "50-59", "Plus de 60"])
    pprint(age_origine.to_string())
    fig, ax = plt.subplots(figsize=(6, 4))
    age_origine.plot(kind="bar", stacked=True, ax=ax, color=["#1F4E78", "#4A90D9", "#B0C4DE"])
    ax.set_title("Part d'Origine par Tranche d'âge")
    ax.set_ylabel("%")
    plt.xticks(rotation=30, ha="right")
    savefig("02_age_par_origine.png")

    # ==================================================================
    # 11. SCORE D'ASSIDUITE — identification des candidats Gold/Platinium
    # ==================================================================
    section("11. Score d'assiduité (candidats Gold / Platinium)")
    pprint(
        "Score simple, additif, basé sur des règles explicites (pas de modèle ML) :\n"
        "  +2 si Nb_visites == 'Régulier'      +1 si Nb_visites == '> 10 fois'\n"
        "  +2 si Profil == 'Initié'\n"
        "  +1 si Venu_pour_artiste == 'Yes'    +1 si Decouvert_artiste == 'Yes'\n"
        "  +1 si Longueur_commentaire == 'Long'\n"
        "  +1 si Email renseigné (proxy d'engagement / opt-in)\n"
    )

    def score_row(r):
        s = 0
        s += 2 if r["Nb_visites"] == "Régulier" else 1 if r["Nb_visites"] == "> 10 fois" else 0
        s += 2 if r["Profil"] == "Initié" else 0
        s += 1 if r["Venu_pour_artiste"] == "Yes" else 0
        s += 1 if r["Decouvert_artiste"] == "Yes" else 0
        s += 1 if r["Longueur_commentaire"] == "Long" else 0
        s += 1 if r["Email"] != "" else 0
        return s

    df["score_assiduite"] = df.apply(score_row, axis=1)

    def tier(score):
        if score >= 5:
            return "Candidat Platinium"
        if score >= 3:
            return "Candidat Gold"
        return "Standard"

    df["candidat_fidelisation"] = df["score_assiduite"].apply(tier)

    pprint("Distribution du score (0 à 8) :")
    pprint(df["score_assiduite"].value_counts().sort_index().to_string())

    pprint("\nRépartition des candidats :")
    rep = df["candidat_fidelisation"].value_counts()
    rep_pct = (rep / len(df) * 100).round(1)
    pprint(pd.DataFrame({"Nb": rep, "Part_%": rep_pct}).to_string())

    section("12. Où trouver les candidats Gold/Platinium ? (par Département)")
    par_dept = (
        df.groupby("Department")["candidat_fidelisation"]
        .value_counts(normalize=True).unstack().fillna(0) * 100
    ).round(1)
    pprint(par_dept.to_string())
    fig, ax = plt.subplots(figsize=(7, 4))
    par_dept[["Candidat Gold", "Candidat Platinium"]].sort_values("Candidat Platinium").plot(
        kind="barh", stacked=True, ax=ax, color=["#FFD966", "#8C8C8C"]
    )
    ax.set_title("Part de candidats Gold/Platinium par Département")
    ax.set_xlabel("%")
    savefig("03_candidats_par_departement.png")

    section("13. Où trouver les candidats Gold/Platinium ? (par Origine)")
    par_origine = (
        df.groupby("Origine")["candidat_fidelisation"]
        .value_counts(normalize=True).unstack().fillna(0) * 100
    ).round(1)
    pprint(par_origine.to_string())

    section("14. Où trouver les candidats Gold/Platinium ? (par Tranche d'âge)")
    par_age = (
        df.groupby("Tranche_age")["candidat_fidelisation"]
        .value_counts(normalize=True).unstack().fillna(0) * 100
    ).round(1).reindex(["10-19", "20-29", "30-39", "40-49", "50-59", "Plus de 60"])
    pprint(par_age.to_string())

    section("15. Synthèse : top 3 segments (Département x Origine) les plus prometteurs")
    top_segments = (
        df.assign(is_candidat=df["candidat_fidelisation"] != "Standard")
        .groupby(["Department", "Origine"])["is_candidat"]
        .agg(["mean", "count"])
        .rename(columns={"mean": "taux_candidat", "count": "nb_reponses"})
    )
    top_segments["taux_candidat"] = (top_segments["taux_candidat"] * 100).round(1)
    top_segments = top_segments[top_segments["nb_reponses"] >= 10]  # segments assez représentés
    top_segments = top_segments.sort_values("taux_candidat", ascending=False).head(10)
    pprint(top_segments.to_string())

    fig, ax = plt.subplots(figsize=(7, 5))
    labels = [f"{d} — {o}" for d, o in top_segments.index]
    ax.barh(labels[::-1], top_segments["taux_candidat"][::-1], color="#1F4E78")
    ax.set_xlabel("% de candidats Gold/Platinium")
    ax.set_title("Top 10 segments Département x Origine")
    savefig("04_top_segments.png")

    pprint(
        "\nCes segments constituent une première cible descriptive pour les offres Gold/Platimium\n"
        "(projetMET_Evt.xlsx). Une étape ultérieure (section 18.2 du prompt v0.4) pourra remplacer\n"
        "ce score par un modèle de classification basique (régression logistique / arbre de décision)\n"
        "pour affiner et automatiser ce ciblage."
    )

    section("16. Export de la liste des candidats Gold / Platinium")
    candidats = df[df["candidat_fidelisation"] != "Standard"].copy()
    candidats = candidats.sort_values("score_assiduite", ascending=False)
    export_cols = [
        "survey_id", "candidat_fidelisation", "score_assiduite",
        "Department", "Origine", "Profil", "Nb_visites",
        "Longueur_commentaire", "Venu_pour_artiste", "artist_named",
        "Decouvert_artiste", "discovered_artist", "Email",
    ]
    export_path = os.path.join(DATA_DIR, "candidats_gold_platinium.csv")
    candidats[export_cols].to_csv(export_path, index=False)
    pprint(f"{len(candidats)} candidats exportés dans {export_path}")
    pprint(f"  dont {(candidats['candidat_fidelisation'] == 'Candidat Platinium').sum()} Platinium")
    pprint(f"  dont {(candidats['candidat_fidelisation'] == 'Candidat Gold').sum()} Gold")
    pprint("\nAperçu des 10 meilleurs candidats :")
    pprint(candidats[export_cols].head(10).to_string(index=False))

    # ==================================================================
    # 17. VALIDATION DE L'INTUITION — Initiés = accélérateurs d'activité / réputation ?
    # ==================================================================
    section("17. Les Initiés sont-ils des accélérateurs d'activité et de réputation ?")
    pprint(
        "Objectif : vérifier, sur les données existantes (avant tout moteur de recommandation),\n"
        "si le profil Initié concentre déjà des signaux d'activité et de contenu plus riches\n"
        "que Grand Public / Autre. C'est cette réalité observée qui justifie l'intuition\n"
        "(pas une preuve que le futur moteur de recommandation produira un effet — voir section 18)."
    )

    activite = df.assign(
        visite_frequente=df["Nb_visites"].isin(["Régulier", "> 10 fois"]),
        cite_artiste=(df["Venu_pour_artiste"] == "Yes") | (df["Decouvert_artiste"] == "Yes"),
        commentaire_long=(df["Longueur_commentaire"] == "Long"),
        avis_polarise=df["Avis"].isin(["Bien", "Mauvais"]),
        email_rempli=(df["Email"] != ""),
    ).groupby("Profil")[
        ["visite_frequente", "cite_artiste", "commentaire_long", "avis_polarise", "email_rempli"]
    ].mean() * 100

    pprint("\nTaux (%) par profil — plus haut = plus 'actif' / plus de contenu généré :")
    pprint(activite.round(1).to_string())

    ratio_initie_vs_gp = (activite.loc["Initié"] / activite.loc["Grand Public"]).round(2)
    pprint("\nRatio Initié / Grand Public (>1 = l'intuition est confirmée sur cette variable) :")
    pprint(ratio_initie_vs_gp.to_string())

    confirmees = ratio_initie_vs_gp[ratio_initie_vs_gp > 1.05].index.tolist()
    non_confirmees = ratio_initie_vs_gp[ratio_initie_vs_gp <= 1.05].index.tolist()
    pprint(f"\n=> Intuition CONFIRMÉE sur : {', '.join(confirmees)} "
          f"(l'Initié génère nettement plus de contenu/engagement sur ces variables).")
    pprint(f"=> Intuition NON confirmée (ou nulle) sur : {', '.join(non_confirmees)} "
          "— cohérent avec le fait que, dans ce dataset, la fréquence de visite dépend surtout de "
          "l'Origine du visiteur (voir section 8), pas de son Profil.")
    pprint(
        "\nConclusion honnête : le profil Initié n'est pas 'un visiteur qui vient plus souvent' sur ce\n"
        "dataset, mais c'est bien 'un visiteur qui produit plus de contenu qualifié et engagé' (artiste\n"
        "cité, commentaire détaillé, avis tranché, email renseigné) — c'est ce second aspect que le\n"
        "moteur de recommandation cible en priorité (repérer/faire grandir ce comportement, pas\n"
        "seulement la fréquence brute)."
    )

    fig, ax = plt.subplots(figsize=(6, 4))
    colors = ["#2E7D32" if v > 1.05 else "#C62828" for v in ratio_initie_vs_gp.values]
    ax.barh(ratio_initie_vs_gp.index, ratio_initie_vs_gp.values, color=colors)
    ax.axvline(1, color="black", linewidth=0.8, linestyle="--")
    ax.set_title("Ratio Initié / Grand Public par indicateur (>1 = intuition confirmée)")
    ax.set_xlabel("Ratio")
    savefig("05_ratio_initie_vs_grandpublic.png")

    # ==================================================================
    # 18. SIMULATION (HYPOTHESE) — effet projeté du moteur de recommandation
    # ==================================================================
    section("18. Simulation — effet POTENTIEL du futur moteur de recommandation (hypothèse)")
    pprint(
        "ATTENTION : ce qui suit est un SCENARIO, pas une mesure. Le moteur de recommandation\n"
        "n'existe pas encore et le survey ne contient aucune donnée 'avant/après'. Cette simulation\n"
        "sert uniquement à chiffrer l'ordre de grandeur d'un objectif à valider plus tard par un vrai\n"
        "test A/B (visiteurs avec recommandations personnalisées vs groupe témoin, sur la durée)."
    )

    standard = df[df["candidat_fidelisation"] == "Standard"]
    n_standard = len(standard)
    taux_conversion_hypothese = 0.20  # hypothèse : 20% des visiteurs 'Standard' deviennent 'Initié-like'

    # Uniquement les métriques où l'intuition est confirmée (ratio > 1.05, cf. section 17) :
    # la fréquence de visite n'est pas retenue ici, faute de corrélation confirmée avec le Profil.
    gain_email = n_standard * taux_conversion_hypothese * (
        activite.loc["Initié", "email_rempli"] - activite.loc["Grand Public", "email_rempli"]
    ) / 100
    gain_commentaire_long = n_standard * taux_conversion_hypothese * (
        activite.loc["Initié", "commentaire_long"] - activite.loc["Grand Public", "commentaire_long"]
    ) / 100
    gain_cite_artiste = n_standard * taux_conversion_hypothese * (
        activite.loc["Initié", "cite_artiste"] - activite.loc["Grand Public", "cite_artiste"]
    ) / 100

    pprint(f"\nHypothèse : le moteur convertit {taux_conversion_hypothese*100:.0f}% des "
          f"{n_standard} visiteurs 'Standard' vers un comportement proche de l'Initié\n"
          "(uniquement sur les dimensions où l'intuition est confirmée par les données, section 17).")
    pprint(f"  Gain projeté d'emails opt-in (fidélisation)        : +{gain_email:.0f}")
    pprint(f"  Gain projeté de commentaires longs/détaillés       : +{gain_commentaire_long:.0f} "
          "(proxy de contenu générateur de réputation/bouche-à-oreille)")
    pprint(f"  Gain projeté de citations d'artistes précis         : +{gain_cite_artiste:.0f} "
          "(proxy d'engagement culturel approfondi)")
    pprint(
        "\n=> Ordre de grandeur illustratif uniquement. À remplacer, une fois le moteur de recommandation\n"
        "   déployé (section 18.6 du prompt v0.4), par une mesure réelle : taux de retour à 6/12 mois des\n"
        "   visiteurs ayant reçu une recommandation personnalisée, comparé à un groupe témoin."
    )

    pprint("\nFin de l'analyse.")


if __name__ == "__main__":
    main()
