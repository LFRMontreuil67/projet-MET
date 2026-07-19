"""
Simulation de trafic — alimente ab_test_log.csv sans clics manuels sur le site
============================================================================
Utile pour tester/démontrer la bascule automatique v1 -> v2 du moteur de
recommandation (utils.get_active_model) et peupler le tableau de bord KPIs
(analyse_ab_test.py) sans avoir à cliquer manuellement des dizaines de fois
sur l'application Streamlit.

IMPORTANT : les interactions générées ici sont SIMULÉES, pas réelles. Elles
servent à la démonstration/aux tests de la mécanique (v1->v2, calcul du
Chi², tableau de bord), pas à produire un vrai résultat métier. À ne pas
confondre avec de vraies données de production.

Logique de simulation du clic (par souci de réalisme minimal) :
  - Le clic simulé est tiré selon une distribution qui dépend du VRAI Profil
    déclaré du visiteur dans le Survey (Initié -> davantage Platinium, etc.).
  - Groupe A/B 'Modèle' : la proposition vient du modèle ML (arbre de décision).
    Si elle correspond à la préférence naturelle du visiteur, sa probabilité de
    la choisir est légèrement renforcée (effet de recommandation personnalisée
    pertinente).
  - Groupe A/B 'Témoin' : la proposition vient d'un score par RÈGLES MÉTIER que
    nous avons définies (non-ML, voir rule_based_proposal), sans renforcement.
    Le test A/B compare ainsi 'notre modèle ML' à 'nos règles métier', et non
    'notre modèle' à 'du hasard' — c'est ce qui crée un écart observable entre
    les 2 groupes, à des fins de démonstration.

Usage : python simulate_ab_test_traffic.py [n_interactions] [seed]
Exemple : python simulate_ab_test_traffic.py 60 1
"""

import os
import sys
import csv
import hashlib

import numpy as np
import pandas as pd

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
SURVEY_PATH = os.path.join(DATA_DIR, "MET_Survey_v0_4.csv")
LOG_PATH = os.path.join(DATA_DIR, "ab_test_log.csv")

AB_LOG_COLUMNS = [
    "email_hash", "date", "groupe", "proba_v1", "proposition_affichee", "choix_clique",
    "Department", "Origine", "Objet_visite", "Avis", "Type_exposition",
]

MIN_ROWS_V2 = 30
SEUIL_PLATINIUM = 0.6
SEUIL_GOLD = 0.3


# ----------------------------------------------------------------------------
# Même arbre de décision maison que utils.py / analyse_ml.py (dupliqué ici
# volontairement : ce script doit rester autonome, sans dépendre d'un import
# cross-dossier fragile vers utils.py, cf. les soucis de chemins rencontrés
# plus tôt sur ce projet).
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

    def _predict_row(self, row, node):
        if node["leaf"]:
            return node["proba"]
        if row[node["feature"]] == 1:
            return self._predict_row(row, node["left"])
        return self._predict_row(row, node["right"])

    def predict_proba_row(self, feature_vector):
        return self._predict_row(feature_vector.to_numpy(dtype=float), self.tree_)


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
    """Réplique exactement la logique de utils.get_active_model (v1/v2) —
    dupliquée ici pour que la simulation utilise le même modèle que l'app."""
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


def assign_ab_group(email):
    h = hashlib.md5(email.strip().lower().encode()).hexdigest()
    return "Modèle" if int(h[-1], 16) % 2 == 0 else "Témoin"


def rule_based_proposal(row):
    """Même score par règles métier (non-ML) que utils.py — voir ce fichier
    pour le détail. Reproduit ici pour que la simulation reste cohérente avec
    ce que fait réellement l'application."""
    score = 0
    score += 2 if row.get("Nb_visites") == "Régulier" else 1 if row.get("Nb_visites") == "> 10 fois" else 0
    score += 2 if row.get("Profil") == "Initié" else 0
    score += 1 if row.get("Venu_pour_artiste") == "Yes" else 0
    score += 1 if row.get("Decouvert_artiste") == "Yes" else 0
    score += 1 if row.get("Longueur_commentaire") == "Long" else 0
    score += 1 if row.get("Email", "") != "" else 0
    if score >= 5:
        return "Platinium"
    elif score >= 3:
        return "Gold"
    return "Newsletter"


# ----------------------------------------------------------------------------
# Simulation du clic, biaisée par le VRAI Profil déclaré (voir docstring du
# module pour la logique et ses limites)
# ----------------------------------------------------------------------------
BASE_CLICK_P = {
    "Initié":       {"Newsletter": 0.20, "Gold": 0.30, "Platinium": 0.50},
    "Grand Public": {"Newsletter": 0.50, "Gold": 0.35, "Platinium": 0.15},
    "Autre":        {"Newsletter": 0.70, "Gold": 0.20, "Platinium": 0.10},
}
NUDGE_FACTOR = 1.6  # renforcement si la proposition mise en avant (groupe Modèle) est pertinente


def simulate_click(profil_reel, proposition_affichee, groupe, rng):
    probs = dict(BASE_CLICK_P[profil_reel])
    if groupe == "Modèle":
        probs[proposition_affichee] *= NUDGE_FACTOR
    total = sum(probs.values())
    probs = {k: v / total for k, v in probs.items()}
    return rng.choice(list(probs.keys()), p=list(probs.values()))


def log_interaction(log_path, email, groupe, proba_v1, proposition_affichee, choix_clique, row):
    entry = {
        "email_hash": hashlib.sha256(email.strip().lower().encode()).hexdigest()[:16],
        "date": pd.Timestamp.now().isoformat(timespec="seconds"),
        "groupe": groupe,
        "proba_v1": round(float(proba_v1), 4),
        "proposition_affichee": proposition_affichee,
        "choix_clique": choix_clique,
        "Department": row.get("Department"), "Origine": row.get("Origine"),
        "Objet_visite": row.get("Objet_visite"), "Avis": row.get("Avis"),
        "Type_exposition": row.get("Type_exposition"),
    }
    file_exists = os.path.isfile(log_path)
    encoding = "utf-8" if file_exists else "utf-8-sig"
    with open(log_path, "a", encoding=encoding, newline="") as f:
        writer = csv.DictWriter(f, fieldnames=AB_LOG_COLUMNS)
        if not file_exists:
            writer.writeheader()
        writer.writerow(entry)


def main():
    n_interactions = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42
    rng = np.random.default_rng(seed)

    print(f"Simulation de {n_interactions} interactions (SIMULÉES, pas de vrais visiteurs).")
    print(f"Log cible : {LOG_PATH}\n")

    survey = pd.read_csv(SURVEY_PATH, keep_default_na=False)
    with_email = survey[survey["Email"] != ""].reset_index(drop=True)
    if len(with_email) == 0:
        print("Aucun email disponible dans le Survey — impossible de simuler.")
        return

    sample = with_email.sample(n=min(n_interactions, len(with_email)), random_state=seed, replace=(n_interactions > len(with_email)))

    v2_deja_signale = False
    for i, (_, row) in enumerate(sample.iterrows(), start=1):
        tree, feature_columns, version, n_rows = get_active_model(survey, LOG_PATH)
        if version.startswith("v2") and not v2_deja_signale:
            print(f"--- Bascule vers le modèle v2 détectée à l'interaction {i} ({n_rows} lignes dans le log) ---\n")
            v2_deja_signale = True

        email = row["Email"]
        groupe = assign_ab_group(email)
        vec = build_feature_vector(row, feature_columns)
        proba = tree.predict_proba_row(vec)

        if proba >= SEUIL_PLATINIUM:
            recommande_modele = "Platinium"
        elif proba >= SEUIL_GOLD:
            recommande_modele = "Gold"
        else:
            recommande_modele = "Newsletter"

        proposition_affichee = recommande_modele if groupe == "Modèle" else rule_based_proposal(row)
        choix = simulate_click(row["Profil"], proposition_affichee, groupe, rng)

        log_interaction(LOG_PATH, email, groupe, proba, proposition_affichee, choix, row)

    print(f"{n_interactions} interactions simulées et ajoutées à {LOG_PATH}.")
    _, _, version_finale, n_rows_finale = get_active_model(survey, LOG_PATH)
    print(f"Modèle actif après cette simulation : {version_finale} ({n_rows_finale} lignes).")
    print("\nLance analyse_ab_test.py pour voir le tableau de bord KPIs à jour.")


if __name__ == "__main__":
    main()
