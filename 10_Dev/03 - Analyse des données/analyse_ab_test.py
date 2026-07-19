"""
KPIs du test A/B — moteur de recommandation (Newsletter / Gold / Platinium)
============================================================================
Lit le log d'interactions (ab_test_log.csv, alimenté par le site au fil de
l'usage réel) et calcule les taux de conversion par groupe (Modèle vs Témoin),
avec un test statistique (Chi², implémentation maison, sans scipy).

Ce script fonctionne dès aujourd'hui même si le log n'existe pas encore : il
explique alors la structure attendue, pour servir de référence tant que le
tracking n'est pas branché sur le site.

Usage : python analyse_ab_test.py
"""

import os
import re
import textwrap
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import sys
# Force l'UTF-8 en sortie, quel que soit l'encodage par défaut de la console
# (corrige un plantage Windows/cp1252 si un caractère spécial est affiché).
if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")



def find_project_root(start_path, marker="09_Data"):
    path = os.path.abspath(start_path)
    while True:
        if os.path.isdir(os.path.join(path, marker)):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            raise FileNotFoundError(f"Impossible de localiser '{marker}' en remontant depuis {start_path}")
        path = parent


PROJECT_ROOT = find_project_root(os.path.abspath(__file__))
DATA_DIR = os.path.join(PROJECT_ROOT, "09_Data")
LOG_PATH = os.path.join(DATA_DIR, "ab_test_log.csv")

FIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures_ab_test")
os.makedirs(FIG_DIR, exist_ok=True)


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def pprint(text, width=100):
    out_lines = []
    for line in str(text).split("\n"):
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


def savefig(name):
    path = os.path.join(FIG_DIR, name)
    plt.tight_layout()
    plt.savefig(path, dpi=110)
    plt.close()
    print(f"[graphique enregistré] {path}")


def chi2_manual(table: pd.DataFrame):
    """Test du Chi² d'indépendance, implémentation maison (sans scipy).
    Retourne (statistique, p-value approx via une table de référence simplifiée)."""
    observed = table.to_numpy(dtype=float)
    row_totals = observed.sum(axis=1, keepdims=True)
    col_totals = observed.sum(axis=0, keepdims=True)
    total = observed.sum()
    expected = row_totals @ col_totals / total
    chi2_stat = ((observed - expected) ** 2 / expected).sum()
    dof = (observed.shape[0] - 1) * (observed.shape[1] - 1)
    return chi2_stat, dof, expected


def main():
    section("0. Objectif de cette analyse")
    pprint(
        "Vérifier si la proposition pilotée par le modèle ML (groupe 'Modèle') convertit "
        "significativement mieux que la proposition du groupe 'Témoin', sur le taux de passage "
        "vers une adhésion Gold ou Platinium."
    )
    pprint(
        "Important : le groupe 'Témoin' ne reçoit PAS une proposition aléatoire. Il reçoit une "
        "proposition issue d'un score de fidélisation construit à partir de RÈGLES MÉTIER que "
        "nous avons définies nous-mêmes (nombre de visites, profil déclaré, engagement autour "
        "d'un artiste, longueur du commentaire, email renseigné — voir analyse_survey.py, "
        "section 11), SANS aucun Machine Learning. Ce test A/B compare donc concrètement "
        "'notre modèle ML' à 'nos règles métier', et non 'notre modèle' à 'du hasard' — une "
        "comparaison plus exigeante et plus honnête."
    )

    section("Repère — c'est quoi le Chi² ?")
    pprint(
        "Le Chi² (« khi-deux ») est un test statistique qui répond à une question simple : "
        "l'écart observé entre le groupe Modèle et le groupe Témoin est-il réel, ou pourrait-il "
        "n'être qu'un hasard de tirage sur ce volume de données ?"
    )
    print()
    pprint(
        "Comment le lire : plus le Chi² est élevé, plus l'écart a des chances d'être réel. On le "
        "compare à un seuil de référence (calculé plus bas, ex. 3,841 pour 2 groupes) :"
    )
    print(
        "  - Chi² AU-DESSUS du seuil  -> l'écart est jugé statistiquement significatif : le\n"
        "    résultat peut raisonnablement être utilisé pour décider (ex. généraliser la\n"
        "    proposition du modèle ML à tous les visiteurs).\n"
        "  - Chi² EN DESSOUS du seuil -> l'écart n'est pas encore fiable : il faut accumuler plus\n"
        "    d'interactions avant de pouvoir conclure, sous peine de baser une décision marketing\n"
        "    sur du bruit statistique plutôt que sur un vrai effet."
    )
    print()
    pprint(
        "En résumé pour un usage marketing : ne pas se fier au seul pourcentage de conversion "
        "(« Modèle 60% vs Témoin 53% », section 2 plus bas) sans regarder le verdict du Chi² "
        "(section 3 plus bas) — un écart de quelques points peut sembler encourageant à l'œil, "
        "tout en restant, statistiquement, un simple coup de dé tant que le volume de données "
        "est faible."
    )

    if not os.path.isfile(LOG_PATH):
        section("Log introuvable — aucune donnée pour le moment")
        pprint(
            f"Fichier attendu : {LOG_PATH}\n\n"
            "Ce fichier est alimenté au fil de l'usage réel du site (pages Expositions "
            "Temporaires / Evènements), à chaque fois qu'un email est reconnu dans le Survey. "
            "Tant qu'aucun visiteur ne s'est identifié, ce fichier n'existe pas encore — c'est "
            "normal, pas une erreur."
        )
        print(
            "\nStructure attendue (une ligne par identification) :\n"
            "  email_hash          : identifiant anonymisé du visiteur (jamais l'email en clair)\n"
            "  date                : date/heure de l'interaction\n"
            "  groupe              : 'Modèle' ou 'Témoin' (assignation stable par hash email)\n"
            "  proba_v1            : probabilité calculée par le modèle actif au moment T\n"
            "  proposition_affichee: option mise en avant ('Newsletter'/'Gold'/'Platinium')\n"
            "  choix_clique        : option réellement choisie par le visiteur\n"
            "  Department, Origine, Objet_visite, Avis, Type_exposition :\n"
            "                        instantané des réponses comportementales du visiteur au\n"
            "                        moment de l'interaction (sert au réentraînement du modèle v2,\n"
            "                        sans avoir besoin de rejoindre l'email en clair)\n"
        )
        pprint(
            "Une fois ce fichier alimenté, relance ce script : il calculera automatiquement les "
            "taux de conversion par groupe et le test statistique associé."
        )
        return

    section("1. Chargement du log")
    log = pd.read_csv(LOG_PATH)
    print(f"Nombre d'interactions enregistrées : {len(log)}")
    pprint(f"Répartition par groupe : {log['groupe'].value_counts().to_dict()}")

    section("2. Taux de conversion par groupe (Gold ou Platinium choisi)")
    log["conversion"] = log["choix_clique"].isin(["Gold", "Platinium"])
    taux = log.groupby("groupe")["conversion"].mean() * 100
    print(taux.round(1).to_string())

    fig, ax = plt.subplots(figsize=(5, 4))
    taux.plot(kind="bar", ax=ax, color=["#1F4E78", "#8C8C8C"])
    ax.set_ylabel("Taux de conversion (%)")
    ax.set_title("Conversion Gold/Platinium — Modèle vs Témoin")
    plt.xticks(rotation=0)
    savefig("01_conversion_par_groupe.png")

    section("3. Test statistique (Chi², maison)")
    table = pd.crosstab(log["groupe"], log["conversion"])
    if table.shape[0] < 2 or table.shape[1] < 2:
        pprint("Pas assez de variabilité dans les données actuelles pour calculer un Chi² "
               "(il faut les 2 groupes ET les 2 issues conversion/non-conversion représentés).")
    else:
        chi2_stat, dof, expected = chi2_manual(table)
        print(f"Chi² = {chi2_stat:.3f}  (degrés de liberté = {dof})")
        seuil_95 = {1: 3.841, 2: 5.991, 3: 7.815}.get(dof, None)
        if seuil_95:
            significatif = chi2_stat > seuil_95
            pprint(f"Seuil critique à 95% de confiance pour {dof} degré(s) de liberté : {seuil_95}. "
                   f"{'Écart statistiquement significatif.' if significatif else 'Écart NON significatif à ce stade — volume probablement insuffisant, à confirmer avec plus de données.'}")

    section("4. Répartition des propositions affichées vs choix réel")
    cross = pd.crosstab(log["proposition_affichee"], log["choix_clique"])
    print(cross.to_string())

    print("\nFin de l'analyse KPIs A/B Test.")


if __name__ == "__main__":
    main()
