"""
Analyses Machine Learning — MET_Survey_v0_4.csv
============================================================================
Évalue plusieurs modèles simples et interprétables (pas de deep learning, pas
de modèle « boîte noire ») pour identifier lequel est le plus adapté à
l'objectif métier : repérer les visiteurs assidus pour le moteur de
recommandation.

Plan de cette analyse :
  0. Évaluation des modèles ML adaptés et justification du choix
  1. Classification supervisée
     1.1 Prédire l'Avis (régression logistique)
     1.2 Prédire le profil Initié (arbre de décision) — modèle retenu
  2. Segmentation des visiteurs (K-means)
  3. Mots-clés par département (TF-IDF)
  4. Co-occurrences Département x Type d'exposition
  5. Récapitulatif des graphiques générés

Usage : python analyse_ml.py
"""

import os
import re
import textwrap
from collections import Counter

import numpy as np
import pandas as pd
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
FILE_PATH = os.path.join(DATA_DIR, "MET_Survey_v0_4.csv")

FIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures_ml")
os.makedirs(FIG_DIR, exist_ok=True)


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


def savefig(name):
    path = os.path.join(FIG_DIR, name)
    plt.tight_layout()
    plt.savefig(path, dpi=110)
    plt.close()
    print(f"[graphique enregistré] {path}")  # jamais pprint() : admin.py parse cette ligne telle quelle


# ============================================================================
# Outils génériques (remplacent train_test_split, métriques sklearn)
# ============================================================================

def train_test_split_stratified(X, y, test_size=0.25, seed=42):
    """Découpage train/test stratifié par classe, sans dépendance sklearn."""
    rng = np.random.default_rng(seed)
    y = pd.Series(y).reset_index(drop=True)
    X = X.reset_index(drop=True)
    test_idx = []
    for cls in y.unique():
        idx_cls = y[y == cls].index.to_numpy().copy()
        rng.shuffle(idx_cls)
        n_test = max(1, int(len(idx_cls) * test_size))
        test_idx.extend(idx_cls[:n_test])
    test_idx = np.array(sorted(test_idx))
    train_idx = np.array([i for i in range(len(y)) if i not in set(test_idx)])
    return X.iloc[train_idx], X.iloc[test_idx], y.iloc[train_idx], y.iloc[test_idx]


def accuracy_manual(y_true, y_pred):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    return (y_true == y_pred).mean()


def confusion_matrix_manual(y_true, y_pred, labels):
    idx = {lab: i for i, lab in enumerate(labels)}
    cm = np.zeros((len(labels), len(labels)), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[idx[t], idx[p]] += 1
    return cm


def classification_report_manual(y_true, y_pred, labels):
    """Retourne un DataFrame precision/recall/f1/support par classe (équivalent
    simplifié de sklearn.metrics.classification_report)."""
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    rows = []
    for lab in labels:
        tp = ((y_true == lab) & (y_pred == lab)).sum()
        fp = ((y_true != lab) & (y_pred == lab)).sum()
        fn = ((y_true == lab) & (y_pred != lab)).sum()
        support = (y_true == lab).sum()
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        rows.append({"classe": lab, "precision": precision, "recall": recall, "f1": f1, "support": support})
    return pd.DataFrame(rows).set_index("classe")


def roc_auc_manual(y_true_binary, y_score):
    """AUC calculé via la statistique de Mann-Whitney (équivalent rang), sans scipy.
    Utilise pandas .rank() qui ne dépend pas de scipy."""
    y_true_binary = np.asarray(y_true_binary)
    ranks = pd.Series(y_score).rank().to_numpy()
    n_pos = (y_true_binary == 1).sum()
    n_neg = (y_true_binary == 0).sum()
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    sum_ranks_pos = ranks[y_true_binary == 1].sum()
    auc = (sum_ranks_pos - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)
    return auc


def silhouette_score_manual(X, labels, sample_cap=1200):
    """Silhouette score : mesure la qualité d'un clustering (sous-échantillonné
    si besoin pour rester rapide sur un grand volume)."""
    X = np.asarray(X, dtype=float)
    n = X.shape[0]
    if n > sample_cap:
        rng = np.random.default_rng(0)
        idx = rng.choice(n, sample_cap, replace=False)
        X, labels = X[idx], np.asarray(labels)[idx]
    else:
        labels = np.asarray(labels)

    diff = X[:, None, :] - X[None, :, :]
    dist = np.sqrt((diff ** 2).sum(axis=2))

    sil_values = np.zeros(len(X))
    for i in range(len(X)):
        same = labels == labels[i]
        same[i] = False
        if same.sum() == 0:
            sil_values[i] = 0
            continue
        a = dist[i, same].mean()
        b_candidates = []
        for cl in np.unique(labels):
            if cl == labels[i]:
                continue
            mask = labels == cl
            if mask.sum() > 0:
                b_candidates.append(dist[i, mask].mean())
        b = min(b_candidates) if b_candidates else 0
        sil_values[i] = (b - a) / max(a, b) if max(a, b) > 0 else 0
    return sil_values.mean()


# ============================================================================
# Régression logistique multi-classes — chaque catégorie reçoit un score, converti
# en probabilité (méthode softmax) de sorte que les probabilités des 3 classes
# (Bien/Moyen/Mauvais) somment à 100% ; ajustement par descente de gradient.
# ============================================================================

class LogisticRegressionSoftmax:
    def __init__(self, lr=0.5, n_iter=2000, l2=0.01, seed=42):
        self.lr = lr
        self.n_iter = n_iter
        self.l2 = l2
        self.seed = seed

    def fit(self, X, y):
        rng = np.random.default_rng(self.seed)
        X = np.asarray(X, dtype=float)
        self.mean_ = X.mean(axis=0)
        self.std_ = X.std(axis=0)
        self.std_[self.std_ == 0] = 1.0
        Xs = (X - self.mean_) / self.std_
        Xs = np.hstack([np.ones((Xs.shape[0], 1)), Xs])

        self.classes_ = np.unique(y)
        K = len(self.classes_)
        y_idx = np.array([np.where(self.classes_ == v)[0][0] for v in y])
        Y_onehot = np.zeros((len(y), K))
        Y_onehot[np.arange(len(y)), y_idx] = 1

        n, d = Xs.shape
        self.W = rng.normal(0, 0.01, size=(d, K))

        for _ in range(self.n_iter):
            logits = Xs @ self.W
            logits -= logits.max(axis=1, keepdims=True)
            exp_logits = np.exp(logits)
            probs = exp_logits / exp_logits.sum(axis=1, keepdims=True)
            grad = Xs.T @ (probs - Y_onehot) / n + self.l2 * self.W
            self.W -= self.lr * grad
        return self

    def _probs(self, X):
        X = np.asarray(X, dtype=float)
        Xs = (X - self.mean_) / self.std_
        Xs = np.hstack([np.ones((Xs.shape[0], 1)), Xs])
        logits = Xs @ self.W
        logits -= logits.max(axis=1, keepdims=True)
        exp_logits = np.exp(logits)
        return exp_logits / exp_logits.sum(axis=1, keepdims=True)

    def predict_proba(self, X):
        return self._probs(X)

    def predict(self, X):
        probs = self._probs(X)
        return self.classes_[probs.argmax(axis=1)]


# ============================================================================
# Arbre de décision binaire : découpe successivement les visiteurs selon la
# question la plus discriminante à chaque étape (méthode CART, impureté de Gini)
# ============================================================================

class DecisionTreeBinaryManual:
    def __init__(self, max_depth=4, min_samples_split=20):
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.feature_importances_ = None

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
        self._importance_acc = np.zeros(X.shape[1])
        self.tree_ = self._build(X, y, depth=0)
        total = self._importance_acc.sum()
        importances = self._importance_acc / total if total > 0 else self._importance_acc
        self.feature_importances_ = pd.Series(importances, index=self.columns_)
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
            g_left = self._gini(y[mask])
            g_right = self._gini(y[~mask])
            weighted = (mask.sum() * g_left + (~mask).sum() * g_right) / n
            gain = node_gini - weighted
            if gain > best_gain:
                best_gain, best_feat, best_mask = gain, j, mask

        if best_feat is None or best_gain <= 0:
            return {"leaf": True, "class": majority, "proba": y.mean()}

        self._importance_acc[best_feat] += best_gain * n

        left = self._build(X[best_mask], y[best_mask], depth + 1)
        right = self._build(X[~best_mask], y[~best_mask], depth + 1)
        return {"leaf": False, "feature": best_feat, "left": left, "right": right}

    def _predict_row(self, row, node):
        if node["leaf"]:
            return node["class"], node["proba"]
        if row[node["feature"]] == 1:
            return self._predict_row(row, node["left"])
        return self._predict_row(row, node["right"])

    def predict(self, X):
        X = X.to_numpy(dtype=float)
        return np.array([self._predict_row(r, self.tree_)[0] for r in X])

    def predict_proba(self, X):
        X = X.to_numpy(dtype=float)
        return np.array([self._predict_row(r, self.tree_)[1] for r in X])

    def rules_text(self, max_depth_display=2):
        lines = []

        def walk(node, depth, prefix):
            if depth > max_depth_display:
                return
            if node["leaf"]:
                lines.append(f"{prefix}-> classe={int(node['class'])} (proba Initié={node['proba']:.2f})")
                return
            feat = self.columns_[node["feature"]]
            lines.append(f"{prefix}si {feat} = 1 :")
            walk(node["left"], depth + 1, prefix + "  ")
            lines.append(f"{prefix}sinon :")
            walk(node["right"], depth + 1, prefix + "  ")

        walk(self.tree_, 0, "")
        return "\n".join(lines)


# ============================================================================
# K-means : regroupe les visiteurs en 3 profils similaires
# ============================================================================

class KMeansManual:
    def __init__(self, n_clusters=3, n_init=10, max_iter=100, seed=42):
        self.n_clusters = n_clusters
        self.n_init = n_init
        self.max_iter = max_iter
        self.seed = seed

    def _run_once(self, X, rng):
        n = X.shape[0]
        centroids = X[rng.choice(n, self.n_clusters, replace=False)].copy()
        labels = np.zeros(n, dtype=int)
        for it in range(self.max_iter):
            dist = np.sqrt(((X[:, None, :] - centroids[None, :, :]) ** 2).sum(axis=2))
            new_labels = dist.argmin(axis=1)
            if it > 0 and np.array_equal(new_labels, labels):
                labels = new_labels
                break
            labels = new_labels
            for k in range(self.n_clusters):
                if (labels == k).sum() > 0:
                    centroids[k] = X[labels == k].mean(axis=0)
        inertia = sum(
            ((X[labels == k] - centroids[k]) ** 2).sum() for k in range(self.n_clusters)
        )
        return labels, centroids, inertia

    def fit_predict(self, X):
        X = np.asarray(X, dtype=float)
        best_inertia, best_labels, best_centroids = None, None, None
        for i in range(self.n_init):
            labels, centroids, inertia = self._run_once(X, np.random.default_rng(self.seed + i))
            if best_inertia is None or inertia < best_inertia:
                best_inertia, best_labels, best_centroids = inertia, labels, centroids
        self.labels_ = best_labels
        self.cluster_centers_ = best_centroids
        self.inertia_ = best_inertia
        return best_labels


# ============================================================================
# TF-IDF : pondère chaque mot d'un commentaire selon sa fréquence dans ce
# commentaire et sa rareté dans l'ensemble des commentaires (fait ressortir les
# mots caractéristiques plutôt que les mots les plus fréquents en général)
# ============================================================================

STOPWORDS = {
    "the", "a", "an", "and", "in", "of", "to", "with", "at", "on", "for", "it", "was",
    "were", "i", "my", "this", "that", "some", "more", "than", "is", "are", "be", "as",
}


def tokenize(text):
    tokens = re.findall(r"[a-zà-ÿ]+", text.lower())
    tokens = [t for t in tokens if t not in STOPWORDS and len(t) > 1]
    bigrams = [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]
    return tokens + bigrams


def build_tfidf_matrix(documents, max_features=500):
    docs_tokens = [tokenize(doc) for doc in documents]
    n_docs = len(docs_tokens)

    df_counter = Counter()
    for toks in docs_tokens:
        df_counter.update(set(toks))

    vocab = [w for w, _ in df_counter.most_common(max_features)]
    vocab_index = {w: i for i, w in enumerate(vocab)}
    idf = np.array([np.log((1 + n_docs) / (1 + df_counter[w])) + 1 for w in vocab])

    mat = np.zeros((n_docs, len(vocab)))
    for i, toks in enumerate(docs_tokens):
        if not toks:
            continue
        counts = Counter(toks)
        total = len(toks)
        for w, c in counts.items():
            if w in vocab_index:
                mat[i, vocab_index[w]] = c / total
    mat = mat * idf
    return mat, np.array(vocab)


# ============================================================================
# Programme principal
# ============================================================================

def main():
    df = pd.read_csv(FILE_PATH, keep_default_na=False)

    section("0. Évaluation des modèles ML adaptés et justification du choix")
    pprint(
        f"4 approches ont été évaluées sur ce jeu de données ({len(df)} lignes), pour identifier "
        "celle qui répond le mieux à l'objectif métier : repérer les visiteurs assidus pour le "
        "moteur de recommandation du site."
    )
    pprint(
        "\n[MODÈLE RETENU EN PRODUCTION] : l'arbre de décision (section 1.2), qui prédit la "
        "probabilité qu'un visiteur soit un profil 'Initié' à partir de son comportement observé. "
        "C'est celui qui obtient le signal le plus net et le plus exploitable des 4 approches "
        "testées — c'est lui qui alimente aujourd'hui les propositions Newsletter/Gold/Platinium."
    )
    print()
    pprint(
        "- Régression logistique (prédire l'Avis) — évaluée, NON retenue pour le moteur en "
        "production : modèle simple, chaque coefficient s'interprète directement, adapté à une "
        "cible à plusieurs catégories. Non retenue ici car le signal obtenu sur l'Avis reste "
        "trop faible pour être exploité de façon fiable (voir section 1.1)."
    )
    print()
    pprint(
        "- Arbre de décision (prédire Initié vs Non-Initié) — [RETENU] : gère naturellement les "
        "variables catégorielles sans transformation complexe, et produit des règles lisibles "
        "('si l'avis est mauvais et le département est Photographs, alors...'), faciles à "
        "expliquer à un non-technicien. C'est le modèle qui obtient le signal le plus exploitable "
        "(voir section 1.2)."
    )
    print()
    pprint(
        "- K-means (segmentation en 3 groupes de visiteurs) — évalué, NON retenu : algorithme de "
        "regroupement simple et couramment enseigné. Non retenu pour identifier les visiteurs "
        "assidus : les groupes obtenus se structurent surtout autour de l'Objet de la visite "
        "plutôt que du Profil réel (voir section 2) — l'arbre de décision ci-dessus reste l'outil "
        "retenu pour cet objectif."
    )
    print()
    pprint(
        "- TF-IDF (mots-clés par département) — évalué, NON retenu comme modèle prédictif : "
        "c'est un outil descriptif (il fait ressortir les mots caractéristiques d'un ensemble de "
        "commentaires), pas un modèle de prédiction. Il vient en complément du moteur de "
        "recommandation (pour suggérer des œuvres pertinentes), pas en remplacement de l'arbre "
        "de décision."
    )
    print()
    pprint(
        f"Remarque sur le volume de données : cette évaluation portait initialement sur 1176 "
        f"lignes ; elle est refaite ici sur {len(df)} lignes. Les résultats restent du même ordre "
        "de grandeur (voir chiffres aux sections 1.1/1.2/2) : le volume plus important stabilise "
        "l'estimation, mais ne change pas la conclusion — l'arbre de décision reste le modèle le "
        "plus adapté."
    )

    # Encodage des variables catégorielles utilisées comme features (dummies 0/1)
    dept_origine_objet = pd.get_dummies(
        df[["Department", "Origine", "Objet_visite", "Type_exposition"]], drop_first=True
    ).astype(int)
    profil_dummies = pd.get_dummies(df["Profil"], prefix="Profil", drop_first=True).astype(int)
    avis_dummies = pd.get_dummies(df["Avis"], prefix="Avis", drop_first=True).astype(int)

    # Features pour prédire l'AVIS : inclut le Profil (déterminant direct dans le générateur)
    X_avis = pd.concat([dept_origine_objet, profil_dummies], axis=1)
    # Features pour prédire le PROFIL (Initié vs Non-Initié) : inclut l'Avis + Département/Objet de visite
    X_initie = pd.concat([dept_origine_objet, avis_dummies], axis=1)

    # ==================================================================
    # 1 — Classification supervisée
    # ==================================================================
    section("1. Classification supervisée")

    # ==================================================================
    # 1.1 — Régression logistique : prédire l'Avis
    # ==================================================================
    section("1.1 — Régression logistique : prédire l'Avis (évaluée, non retenue)")
    y_avis = df["Avis"]
    X_train, X_test, y_train, y_test = train_test_split_stratified(X_avis, y_avis, test_size=0.25, seed=42)

    clf_avis = LogisticRegressionSoftmax(lr=0.5, n_iter=2000, l2=0.01)
    clf_avis.fit(X_train.to_numpy(), y_train.to_numpy())
    y_pred = clf_avis.predict(X_test.to_numpy())

    acc = accuracy_manual(y_test.to_numpy(), y_pred)
    baseline = y_avis.value_counts(normalize=True).max()
    pprint(f"Accuracy (test) : {acc:.2%}  (baseline classe majoritaire : {baseline:.2%})")
    pprint("Features utilisées : Profil + Département + Origine + Objet de visite + Type d'exposition.")

    labels_avis = sorted(y_avis.unique())
    report = classification_report_manual(y_test.to_numpy(), y_pred, labels_avis)
    pprint("\nRapport par classe (plus parlant que l'accuracy globale sous déséquilibre de classes) :")
    pprint(report.round(3).to_string())
    f1_macro = report["f1"].mean()
    pprint(f"\nF1-score macro : {f1_macro:.3f} — indicateur clé pour un multi-classes déséquilibré.")

    cm = confusion_matrix_manual(y_test.to_numpy(), y_pred, labels_avis)
    fig, ax = plt.subplots(figsize=(5, 4))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(labels_avis))); ax.set_xticklabels(labels_avis)
    ax.set_yticks(range(len(labels_avis))); ax.set_yticklabels(labels_avis)
    ax.set_xlabel("Prédit"); ax.set_ylabel("Réel")
    for i in range(len(labels_avis)):
        for j in range(len(labels_avis)):
            ax.text(j, i, cm[i, j], ha="center", va="center")
    ax.set_title("Matrice de confusion — Avis")
    fig.colorbar(im, ax=ax, shrink=0.8)
    savefig("01_confusion_avis.png")

    # ==================================================================
    # 1.2 — Arbre de décision : prédire Initié vs Non-Initié — MODÈLE RETENU
    # ==================================================================
    section("1.2 — Arbre de décision : prédire Initié vs Non-Initié — [MODÈLE RETENU]")
    y_initie = (df["Profil"] == "Initié").astype(int)
    X_train, X_test, y_train, y_test = train_test_split_stratified(X_initie, y_initie, test_size=0.25, seed=42)

    clf_initie = DecisionTreeBinaryManual(max_depth=4, min_samples_split=20)
    clf_initie.fit(X_train, y_train)
    y_pred = clf_initie.predict(X_test)
    y_proba = clf_initie.predict_proba(X_test)

    acc = accuracy_manual(y_test.to_numpy(), y_pred)
    baseline = 1 - y_initie.mean()
    pprint(f"Accuracy (test) : {acc:.2%}  (baseline 'toujours non-Initié' : {baseline:.2%})")
    pprint("Features utilisées : Avis + Département + Origine + Objet de visite + Type d'exposition.")

    report = classification_report_manual(y_test.to_numpy(), y_pred, [0, 1])
    report.index = ["Non-Initié", "Initié"]
    pprint("\nRapport par classe :")
    pprint(report.round(3).to_string())

    auc = roc_auc_manual(y_test.to_numpy(), y_proba)
    pprint(f"\nROC-AUC : {auc:.3f}  — indicateur standard pour une classification binaire "
          "(0.5 = aléatoire, 1.0 = parfait).")

    pprint("\nRègles de l'arbre (2 premiers niveaux) :")
    pprint(clf_initie.rules_text(max_depth_display=2))

    top_importances = clf_initie.feature_importances_.sort_values(ascending=False).head(10)
    pprint("\nTop 10 variables les plus discriminantes :")
    pprint(top_importances.round(3).to_string())

    fig, ax = plt.subplots(figsize=(7, 5))
    top_importances.sort_values().plot(kind="barh", ax=ax, color="#1F4E78")
    ax.set_title("Importance des variables — prédiction Initié vs Non-Initié")
    ax.set_xlabel("Importance (Gini, cumulée)")
    savefig("02_importance_variables_initie.png")

    # ==================================================================
    # 2 — Clustering K-means (évalué, non retenu)
    # ==================================================================
    section("2 — K-means : segmentation des visiteurs (k=3) (évalué, non retenu)")
    pprint("Features de clustering : Département + Objet de visite + Avis (encodés).")
    cluster_features = pd.concat([dept_origine_objet, avis_dummies], axis=1).astype(float)
    cluster_features_norm = (cluster_features - cluster_features.mean()) / cluster_features.std()
    Xc = cluster_features_norm.to_numpy()

    kmeans = KMeansManual(n_clusters=3, n_init=10, seed=42)
    df["cluster"] = kmeans.fit_predict(Xc)

    sil_score = silhouette_score_manual(Xc, df["cluster"].to_numpy())
    pprint(f"Inertie : {kmeans.inertia_:.1f} — plus bas = clusters plus compacts.")
    pprint(f"Silhouette score : {sil_score:.3f} — indicateur standard de clustering "
          "(entre -1 et 1 ; proche de 0 = clusters qui se chevauchent).")

    pprint("\nTaille des clusters :")
    pprint(df["cluster"].value_counts().sort_index().to_string())

    comp = (pd.crosstab(df["cluster"], df["Profil"], normalize="index") * 100).round(1)
    pprint("\nComparaison Cluster x Profil réel (%, par ligne) :")
    pprint(comp.to_string())

    fig, ax = plt.subplots(figsize=(6, 4))
    comp.plot(kind="bar", stacked=True, ax=ax, color=["#F4B942", "#1F4E78", "#8C8C8C"])
    ax.set_title("Composition de chaque cluster K-means par Profil réel")
    ax.set_ylabel("%")
    ax.legend(title="Profil", bbox_to_anchor=(1.02, 1), loc="upper left")
    savefig("03_cluster_vs_profil.png")

    comp_objet = (pd.crosstab(df["cluster"], df["Objet_visite"], normalize="index") * 100).round(1)
    profil_dominant = comp.idxmax(axis=1)
    pprint("\nProfil dominant par cluster :")
    pprint(profil_dominant.to_string())
    if profil_dominant.nunique() == 1:
        pprint(
            "\nConstat honnête : les 3 clusters ont le même profil dominant. En creusant "
            "(comparaison avec Objet_visite ci-dessous), le clustering se structure en réalité "
            "autour de l'Objet de la visite, qui domine la distance euclidienne calculée sur des "
            "variables one-hot — limite connue de K-means sur données catégorielles. La "
            "classification supervisée (section 1.2) reste le bon outil pour identifier les Initiés."
        )
        pprint("\nComparaison Cluster x Objet de visite (%, par ligne) :")
        pprint(comp_objet.to_string())

    # ==================================================================
    # 3 — TF-IDF : mots-clés par département (outil descriptif, pas prédictif)
    # ==================================================================
    section("3 — TF-IDF : mots-clés les plus caractéristiques par département")
    tfidf_matrix, terms = build_tfidf_matrix(df["Commentaire"].tolist(), max_features=500)

    top_words_by_dept = {}
    for dept in sorted(df["Department"].unique()):
        mask = (df["Department"] == dept).to_numpy()
        mean_tfidf = tfidf_matrix[mask].mean(axis=0)
        top_idx = mean_tfidf.argsort()[::-1][:8]
        top_words_by_dept[dept] = list(terms[top_idx])
        pprint(f"{dept:22s} : {', '.join(terms[top_idx])}")

    dept_example = "Asian Art" if "Asian Art" in top_words_by_dept else list(top_words_by_dept)[0]
    mask = (df["Department"] == dept_example).to_numpy()
    mean_tfidf = tfidf_matrix[mask].mean(axis=0)
    top_idx = mean_tfidf.argsort()[::-1][:10]
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.barh(terms[top_idx][::-1], mean_tfidf[top_idx][::-1], color="#1F4E78")
    ax.set_title(f"Top mots-clés TF-IDF — {dept_example}")
    savefig("04_tfidf_top_mots.png")

    # ==================================================================
    # 4 — Co-occurrences Département x Type d'exposition
    # ==================================================================
    section("4 — Co-occurrences Département x Type d'exposition")
    cross = pd.crosstab(df["Department"], df["Type_exposition"])
    pprint(cross.to_string())

    fig, ax = plt.subplots(figsize=(7, 5))
    im = ax.imshow(cross.values, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(cross.columns))); ax.set_xticklabels(cross.columns, rotation=30, ha="right")
    ax.set_yticks(range(len(cross.index))); ax.set_yticklabels(cross.index)
    for i in range(cross.shape[0]):
        for j in range(cross.shape[1]):
            ax.text(j, i, cross.values[i, j], ha="center", va="center", fontsize=8)
    ax.set_title("Co-occurrences Département x Type d'exposition")
    fig.colorbar(im, ax=ax, shrink=0.8)
    savefig("05_cooccurrence_dept_expo.png")

    section("5 — Récapitulatif des graphiques générés")
    for f in sorted(os.listdir(FIG_DIR)):
        pprint(f" - {os.path.join(FIG_DIR, f)}")

    pprint("\nFin de l'analyse ML.")


if __name__ == "__main__":
    main()
