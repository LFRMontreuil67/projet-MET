"""
Écarts Scoring (règles métier) vs Modèle ML — export Excel pour démonstration
============================================================================
Sélectionne des cas concrets où le modèle ML recommande un palier de
fidélisation supérieur à celui du scoring par règles métier (non-ML), pour
illustrer la valeur ajoutée du Machine Learning en restitution.

Utilise le modèle ACTIF (v1 ou v2, selon ab_test_log.csv, exactement comme
l'application Streamlit) — pas un modèle recalculé ou approximatif.

La justification du choix ML n'est pas un texte générique : elle est tracée
directement depuis les vraies conditions de l'arbre de décision qui ont mené
à la prédiction pour ce visiteur précis.

Usage : python analyse_ecarts_scoring_ml.py [n_cas]
Exemple : python analyse_ecarts_scoring_ml.py 10
"""

import sys
import os
import re
import textwrap

# Force l'UTF-8 en sortie, quel que soit l'encodage par défaut de la console
# (corrige un plantage Windows/cp1252 si un caractère spécial est affiché).
if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment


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
SURVEY_PATH = os.path.join(DATA_DIR, "MET_Survey_v0_4.csv")
LOG_PATH = os.path.join(DATA_DIR, "ab_test_log.csv")
OUTPUT_PATH = os.path.join(DATA_DIR, "ecarts_scoring_vs_ml.xlsx")

MIN_ROWS_V2 = 30
SEUIL_PLATINIUM = 0.6
SEUIL_GOLD = 0.3
TIER_RANK = {"Newsletter": 0, "Gold": 1, "Platinium": 2}


# ----------------------------------------------------------------------------
# Même arbre de décision maison que utils.py / analyse_ml.py
# ----------------------------------------------------------------------------
class _DecisionTreeBinary:
    def __init__(self, max_depth=4, min_samples_split=20):
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split

    @staticmethod
    def _gini(y):
        if len(y) == 0:
            return 0
        p = y.mean()
        return 1 - p ** 2 - (1 - p) ** 2

    def fit(self, X, y):
        self.columns_ = list(X.columns)
        X = X.to_numpy(dtype=float)
        y = np.asarray(y, dtype=float)
        self.tree_ = self._build(X, y, depth=0)
        return self

    def _build(self, X, y, depth):
        n = len(y)
        node_gini = self._gini(y)
        majority = 1 if y.mean() >= 0.5 else 0
        if depth >= self.max_depth or n < self.min_samples_split or node_gini == 0:
            return {"leaf": True, "class": majority, "proba": y.mean()}
        best_gain, best_feat, best_mask = -1, None, None
        for j in range(X.shape[1]):
            col = X[:, j]
            if len(np.unique(col)) < 2:
                continue
            mask = col == 1
            if mask.sum() == 0 or (~mask).sum() == 0:
                continue
            g_left, g_right = self._gini(y[mask]), self._gini(y[~mask])
            weighted = (mask.sum() * g_left + (~mask).sum() * g_right) / n
            gain = node_gini - weighted
            if gain > best_gain:
                best_gain, best_feat, best_mask = gain, j, mask
        if best_feat is None or best_gain <= 0:
            return {"leaf": True, "class": majority, "proba": y.mean()}
        left = self._build(X[best_mask], y[best_mask], depth + 1)
        right = self._build(X[~best_mask], y[~best_mask], depth + 1)
        return {"leaf": False, "feature": best_feat, "left": left, "right": right}

    def predict_proba_row(self, feature_vector):
        row = feature_vector.to_numpy(dtype=float)
        node = self.tree_
        while not node["leaf"]:
            node = node["left"] if row[node["feature"]] == 1 else node["right"]
        return node["proba"]

    def trace_path(self, feature_vector):
        """Retourne la liste des conditions réellement suivies dans l'arbre
        pour ce visiteur précis, jusqu'à la feuille finale."""
        row = feature_vector.to_numpy(dtype=float)
        node = self.tree_
        conditions = []
        while not node["leaf"]:
            feat_name = self.columns_[node["feature"]]
            went_left = row[node["feature"]] == 1
            conditions.append((feat_name, went_left))
            node = node["left"] if went_left else node["right"]
        return conditions, node["proba"]


def build_training_matrix(df):
    a = pd.get_dummies(df[["Department", "Origine", "Objet_visite", "Type_exposition"]], drop_first=True).astype(int)
    b = pd.get_dummies(df["Avis"], prefix="Avis", drop_first=True).astype(int)
    return pd.concat([a, b], axis=1)


def build_feature_vector(row, feature_columns):
    vec = pd.Series(0, index=feature_columns, dtype=float)
    prefixes = {
        "Department_": row.get("Department"), "Origine_": row.get("Origine"),
        "Objet_visite_": row.get("Objet_visite"), "Type_exposition_": row.get("Type_exposition"),
        "Avis_": row.get("Avis"),
    }
    for col in feature_columns:
        for prefix, value in prefixes.items():
            if col.startswith(prefix) and col[len(prefix):] == value:
                vec[col] = 1
    return vec


def get_active_model(survey_df, log_path, min_rows=MIN_ROWS_V2):
    """Réplique exactement utils.get_active_model : v2 si assez de lignes
    exploitables dans le log, sinon v1 (démarrage à froid)."""
    if os.path.isfile(log_path):
        log = pd.read_csv(log_path)
        log = log.dropna(subset=["choix_clique", "Department", "Origine", "Objet_visite", "Avis", "Type_exposition"])
        if len(log) >= min_rows:
            X = build_training_matrix(log)
            y = log["choix_clique"].isin(["Gold", "Platinium"]).astype(int)
            tree = _DecisionTreeBinary(max_depth=4, min_samples_split=max(10, min_rows // 3))
            tree.fit(X, y)
            return tree, list(X.columns), "v2 (comportement réel)", len(log)

    X = build_training_matrix(survey_df)
    y = (survey_df["Profil"] == "Initié").astype(int)
    tree = _DecisionTreeBinary(max_depth=4, min_samples_split=20)
    tree.fit(X, y)
    return tree, list(X.columns), "v1 (démarrage à froid)", len(survey_df)


def rule_based_score(row):
    """Identique à utils._rule_based_proposal, mais retourne aussi le score
    numérique (0-6), pas seulement le palier final."""
    score = 0
    score += 2 if row.get("Nb_visites") == "Régulier" else 1 if row.get("Nb_visites") == "> 10 fois" else 0
    score += 2 if row.get("Profil") == "Initié" else 0
    score += 1 if row.get("Venu_pour_artiste") == "Yes" else 0
    score += 1 if row.get("Decouvert_artiste") == "Yes" else 0
    score += 1 if row.get("Longueur_commentaire") == "Long" else 0
    score += 1 if row.get("Email", "") != "" else 0
    tier = "Platinium" if score >= 5 else "Gold" if score >= 3 else "Newsletter"
    return score, tier


def tier_from_proba(proba):
    if proba >= SEUIL_PLATINIUM:
        return "Platinium"
    elif proba >= SEUIL_GOLD:
        return "Gold"
    return "Newsletter"


HUMAN_LABELS = {
    "Department_": "Département",
    "Origine_": "Origine",
    "Objet_visite_": "Objet de la visite",
    "Type_exposition_": "Type d'exposition",
    "Avis_": "Avis",
}


def humanize_condition(feat_name, went_left):
    for prefix, label in HUMAN_LABELS.items():
        if feat_name.startswith(prefix):
            valeur = feat_name[len(prefix):]
            verdict = "OUI" if went_left else "NON"
            return f"{label} = {valeur} ? {verdict}"
    return f"{feat_name} : {'OUI' if went_left else 'NON'}"


def build_justification(conditions, proba):
    if not conditions:
        return f"Aucune condition discriminante trouvée (feuille racine) — probabilité de base : {proba:.0%}."
    lignes = [humanize_condition(f, l) for f, l in conditions]
    return " → ".join(lignes) + f" ⇒ probabilité estimée par le modèle : {proba:.0%}."


def main():
    n_cas = int(sys.argv[1]) if len(sys.argv) > 1 else 10

    print(f"Chargement du Survey ({SURVEY_PATH})...")
    survey = pd.read_csv(SURVEY_PATH, keep_default_na=False)

    tree, feature_columns, version_modele, n_rows_modele = get_active_model(survey, LOG_PATH)
    print(f"Modèle actif : {version_modele} — entraîné sur {n_rows_modele} ligne(s).")

    with_email = survey[survey["Email"] != ""].reset_index(drop=True)
    print(f"{len(with_email)} visiteurs avec email disponibles pour la comparaison.")

    rows = []
    for _, row in with_email.iterrows():
        score, tier_regles = rule_based_score(row)
        vec = build_feature_vector(row, feature_columns)
        proba = tree.predict_proba_row(vec)
        tier_ml = tier_from_proba(proba)
        conditions, proba_feuille = tree.trace_path(vec)

        ecart = TIER_RANK[tier_ml] - TIER_RANK[tier_regles]
        if ecart > 0:  # le ML propose un palier supérieur au scoring par règles
            rows.append({
                "Email": row["Email"],
                "Score_regles (0-6)": score,
                "Choix_scoring": tier_regles,
                "Proba_ML": round(proba, 3),
                "Choix_ML": tier_ml,
                "Ecart_paliers": ecart,
                "Justification_ML": build_justification(conditions, proba_feuille),
                "Department": row["Department"],
                "Origine": row["Origine"],
                "Profil_declare": row["Profil"],
                "Avis": row["Avis"],
            })

    if not rows:
        print("Aucun écart trouvé où le ML propose un palier supérieur au scoring — "
              "essaie avec un modèle v2 plus riche (plus d'interactions dans ab_test_log.csv).")
        return

    result = pd.DataFrame(rows)
    result = result.sort_values(["Ecart_paliers", "Proba_ML"], ascending=[False, False]).reset_index(drop=True)

    n_chemins_uniques = result["Justification_ML"].nunique()
    print(f"\n{len(result)} écarts trouvés au total, répartis sur seulement "
          f"{n_chemins_uniques} chemin(s) de décision distinct(s) dans l'arbre "
          f"(arbre peu profond, cohérent avec {n_rows_modele} lignes d'entraînement).")

    # Un seul exemple par chemin de décision unique, pour une vraie diversité de
    # cas en démonstration (au lieu de répéter 77 fois le même chemin).
    result_diversifie = (
        result.sort_values(["Ecart_paliers", "Proba_ML"], ascending=[False, False])
        .drop_duplicates(subset="Justification_ML", keep="first")
        .reset_index(drop=True)
    )

    if len(result_diversifie) < n_cas:
        print(f"Seulement {len(result_diversifie)} chemin(s) unique(s) disponible(s) "
              f"(< {n_cas} demandés) — complément avec d'autres visiteurs sur ces mêmes "
              f"chemins, pour varier au moins Département/Origine/Email.")
        deja_pris = set(result_diversifie["Justification_ML"])
        complement = (
            result[~result.index.isin(result_diversifie.index)]
            .sort_values(["Ecart_paliers", "Proba_ML"], ascending=[False, False])
        )
        result = pd.concat([result_diversifie, complement]).drop_duplicates(subset="Email").head(n_cas).reset_index(drop=True)
    else:
        result = result_diversifie.head(n_cas).reset_index(drop=True)

    print(f"\n{len(result)} cas retenus (sur {len(rows)} écarts trouvés au total) :")
    print(result[["Email", "Score_regles (0-6)", "Choix_scoring", "Proba_ML", "Choix_ML"]].to_string(index=False))

    result.to_excel(OUTPUT_PATH, index=False, sheet_name="Ecarts_Scoring_vs_ML")

    wb = load_workbook(OUTPUT_PATH)
    ws = wb["Ecarts_Scoring_vs_ML"]
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    for cell in ws[1]:
        cell.font = Font(name="Arial", bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for row_cells in ws.iter_rows(min_row=2):
        for cell in row_cells:
            cell.font = Font(name="Arial")
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    widths = {"A": 28, "B": 14, "C": 14, "D": 12, "E": 12, "F": 14, "G": 70, "H": 16, "I": 12, "J": 16, "K": 14}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    for r in range(2, ws.max_row + 1):
        ws.row_dimensions[r].height = 45

    ws2 = wb.create_sheet("A_propos")
    ws2["A1"] = "Modèle ML utilisé"
    ws2["B1"] = version_modele
    ws2["A2"] = "Nombre de lignes d'entraînement"
    ws2["B2"] = n_rows_modele
    ws2["A3"] = "Date de génération"
    ws2["B3"] = pd.Timestamp.now().isoformat(timespec="seconds")
    ws2["A4"] = "Note"
    ws2["B4"] = ("Seuls les cas où le modèle ML recommande un palier STRICTEMENT supérieur au "
                 "scoring par règles métier sont listés ici (démonstration de la valeur ajoutée du ML).")
    ws2["A5"] = "Diversité des cas"
    ws2["B5"] = (f"{n_chemins_uniques} chemin(s) de décision distinct(s) trouvé(s) dans l'arbre pour "
                 f"cette exécution. Un seul exemple par chemin est conservé en priorité, pour éviter "
                 f"de répéter le même cas — avec un faible volume d'entraînement, l'arbre reste peu "
                 f"profond (peu de feuilles), donc plusieurs visiteurs différents peuvent partager "
                 f"exactement le même chemin de décision. Plus le volume de ab_test_log.csv "
                 f"augmentera, plus l'arbre pourra se différencier et proposer des cas plus variés.")
    for row_cells in ws2.iter_rows():
        for cell in row_cells:
            cell.font = Font(name="Arial")
    ws2.column_dimensions["A"].width = 30
    ws2.column_dimensions["B"].width = 80

    wb.save(OUTPUT_PATH)
    print(f"\nFichier généré : {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
