import os
import csv
import hashlib
import pandas as pd
import streamlit as st
import requests

@st.cache_data
def load_met_excel(filepath: str) -> pd.DataFrame:
    df = pd.read_excel(filepath, dtype={"Object_ID": str, "Object _MET_ID": str})
    df.columns = df.columns.str.strip()
    return df
    
def get_primary_image(object_id):
    url = f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{object_id}"
    data = requests.get(url).json()
    return data.get("primaryImage") or data.get("primaryImageSmall")

def truncate_medium(text, max_len=30):
    """Tronque à la 1ère virgule ou point ; sinon à max_len caractères
    en conservant le dernier mot entier (coupe au dernier espace)."""
    if pd.isna(text):
        return ""
    text = str(text)

    positions = [text.find(c) for c in (",", ".") if c in text]
    if positions:
        text = text[: min(positions)]

    text = text.strip()
    if len(text) > max_len:
        truncated = text[:max_len]
        last_space = truncated.rfind(" ")
        text = truncated[:last_space] if last_space > 0 else truncated

    return text.strip()

def truncate_text(text, max_len=160):
    """Tronque un paragraphe à max_len caractères, en conservant le dernier mot
    entier (coupe au dernier espace) et en ajoutant une ellipse — contrairement
    à truncate_medium (qui coupe au premier point/virgule, adapté aux légendes
    courtes mais pas aux textes de présentation)."""
    if pd.isna(text):
        return ""
    text = str(text).strip()
    if len(text) <= max_len:
        return text
    truncated = text[:max_len]
    last_space = truncated.rfind(" ")
    truncated = truncated[:last_space] if last_space > 0 else truncated
    return truncated.strip() + "…"


def apply_photo_frame_style():
    st.markdown(
        """
        <style>
        .photo-frame {
            background-color: #f0f0f0;
            padding: 20px;
            border-radius: 10px;
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 16px;
        }
        .photo-frame > div {
            width: calc(25% - 16px);
        }
        .photo-frame img {
            border: 2px solid #a8d4f0;
            border-radius: 6px;
            height: 150px;
            width: 100%;
            object-fit: cover;
        }
        .photo-frame p {
            text-align: center;
            font-size: 13px;
            margin: 4px 0;
        }
        .photo-frame p.medium {
            font-size: 11px;
            color: #666;
            font-style: italic;
            margin: 2px 0;
        }
        .photo-frame p.author {
            font-size: 11px;
            color: #333;
            font-weight: 600;
            margin: 2px 0;
        }
        .photo-frame p.meta {
            font-size: 10px;
            color: #888;
            margin: 1px 0;
        }
        .photo-frame p.desc {
            font-size: 11px;
            color: #444;
            margin: 2px 0;
        }
        .photo-frame a.met-link {
            font-size: 11px;
            color: #1a73e8;
            text-decoration: none;
        }
        .photo-frame a.met-link:hover {
            text-decoration: underline;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

def style_top_nav():
    """Bandeau horizontal (st.navigation position='top') mis en évidence :
    fond bleu clair sur toute la largeur, texte plus grand et en gras."""
    st.markdown(
        """
        <style>
        [data-testid="stHeader"] {
            background-color: #d6ecff !important;
            border-bottom: 2px solid #808080 !important;
        }
        [data-testid="stHeader"] p,
        [data-testid="stHeader"] span,
        [data-testid="stHeader"] div[data-testid="stMarkdownContainer"] {
            font-weight: 700 !important;
            font-size: 1.2rem !important;
            color: #0d4f8b !important;
        }
        .block-container,
        [data-testid="stMainBlockContainer"] {
            padding-top: 1.5rem !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

def render_entree_image(image_path, left_image_path=None, right_image_path=None, height=280, gap=100, side_max_width=187):
    """Bandeau bleu clair pleine largeur. Les images gauche/droite sont collées
    aux bords extrêmes de la page mais limitées en largeur (side_max_width) pour
    ne pas dominer le visuel ; la photo centrale du MET garde un espace généreux
    (gap) de chaque côté, sans les toucher."""
    from PIL import Image
    from io import BytesIO
    import base64

    def _encode(path, target_height, crop_to_width=None):
        img = Image.open(path).convert("RGB")
        ratio = target_height / img.height
        new_width = max(1, int(img.width * ratio))
        img = img.resize((new_width, target_height))
        if crop_to_width and new_width > crop_to_width:
            left = (new_width - crop_to_width) // 2
            img = img.crop((left, 0, left + crop_to_width, target_height))
        buffer = BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        return base64.b64encode(buffer.getvalue()).decode()

    center_b64 = _encode(image_path, height)
    left_html = ""
    right_html = ""

    if left_image_path:
        left_b64 = _encode(left_image_path, height)
        left_html = f'<img src="data:image/jpeg;base64,{left_b64}" style="height:{height}px; width:{side_max_width}px; display:block; object-fit:cover;" />'

    if right_image_path:
        right_b64 = _encode(right_image_path, height)
        right_html = f'<img src="data:image/jpeg;base64,{right_b64}" style="height:{height}px; width:{side_max_width}px; display:block; object-fit:cover;" />'

    st.markdown(
        f"""
        <div style="background-color:#d6ecff; border-top:2px solid #808080; border-bottom:2px solid #808080;
                    width:100vw; margin-left:calc(50% - 50vw); margin-right:calc(50% - 50vw);
                    display:flex; align-items:flex-start; justify-content:space-between;">
            {left_html}
            <div style="flex:1; display:flex; justify-content:center;">
                <img src="data:image/jpeg;base64,{center_b64}" style="height:{height}px; width:auto; display:block;
                            border-radius:8px; border:2px solid #333; flex-shrink:0; margin:0 {gap}px;" />
            </div>
            {right_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

# Départements représentés dans le dataset (nom exact -> slug de fichier)
DEPARTMENTS = {
    "Arts of Africa": "arts_of_africa",
    "Asian Art": "asian_art",
    "European Paintings": "european_paintings",
    "Islamic Art": "islamic_art",
    "Modern Art": "modern_art",
    "Photographs": "photographs",
    "The American Wing": "the_american_wing",
}

def render_department_page(department_name: str, n_photos: int = 8):
    """Page de présentation d'un département : filtre par Culture +
    grille de photos (2 lignes de 4 par défaut), avec les infos détaillées
    de chaque œuvre."""
    import html

    df = st.session_state.df
    dept_df = df[df["Department"] == department_name]

    st.title(department_name)
    st.write(f"Présentation de la collection : {department_name}")

    cultures = ["Tous"] + sorted(dept_df["Culture"].dropna().unique().tolist())
    col_filter, _ = st.columns([1, 3])
    culture = col_filter.selectbox("Culture", cultures)

    filtered = dept_df.copy()
    if culture != "Tous":
        filtered = filtered[filtered["Culture"] == culture]

    filtered = filtered.head(n_photos).reset_index(drop=True)
    n = len(filtered)

    st.write(f"{n} résultat(s) affiché(s)")

    if n == 0:
        st.write("Aucune œuvre trouvée pour ces critères.")
        return

    apply_photo_frame_style()

    cards = []
    for i in range(n):
        row = filtered.iloc[i]
        image_url = get_primary_image(row["Object_ID"])

        title = html.escape(str(row["Objec_ Name"])) if pd.notna(row["Objec_ Name"]) else ""
        artist = html.escape(truncate_medium(row["Artist_Name"])) if pd.notna(row["Artist_Name"]) else ""
        date = html.escape(str(row["Obj_Estimated_Date"])) if pd.notna(row["Obj_Estimated_Date"]) else ""
        medium = html.escape(truncate_medium(row["Medium"])) if pd.notna(row["Medium"]) else ""
        year = html.escape(str(row["Acquisition_Year"])) if pd.notna(row["Acquisition_Year"]) else ""
        desc = html.escape(truncate_medium(row["Desc_Artiste"])) if pd.notna(row["Desc_Artiste"]) else ""
        url = row["Object_URL"] if pd.notna(row["Object_URL"]) else None

        link_html = (
            f'<a class="met-link" href="{html.escape(str(url))}" target="_blank">Voir sur le MET</a>'
            if url else ""
        )

        image_html = f'<img src="{image_url}" />' if image_url else "<p>Pas d'image</p>"

        cards.append(
            f'<div>{image_html}'
            f'<p class="caption">{title}</p>'
            f'<p class="author">{artist}</p>'
            f'<p class="meta">{date} — Acquis en {year}</p>'
            f'<p class="medium">{medium}</p>'
            f'<p class="desc">{desc}</p>'
            f'{link_html}</div>'
        )

    gallery_html = '<div class="photo-frame">' + "".join(cards) + "</div>"
    st.markdown(gallery_html, unsafe_allow_html=True)

def render_new_acquisitions_page(year: int, n_works: int = 6):
    """Page 'Nouvelles acquisitions' pour une année donnée : 6 œuvres,
    une ligne par œuvre, photo à gauche / description à droite."""
    df = st.session_state.df

    subset = df[
        (df["Acquisition_Year"] == year)
        & (df["Object_URL"].notna())
        & (df["Is Public Domain"] == True)
    ].head(n_works).reset_index(drop=True)

    st.title(f"Nouvelles acquisitions {year}")
    st.write(f"{len(subset)} œuvre(s) acquise(s) en {year}")

    if subset.empty:
        st.write("Aucune œuvre trouvée pour cette année.")
        return

    for i in range(len(subset)):
        row = subset.iloc[i]
        col_img, col_desc = st.columns([1, 2])

        image_url = get_primary_image(row["Object_ID"])
        with col_img:
            if image_url:
                st.image(image_url, width=200)
            else:
                st.write("Pas d'image")

        with col_desc:
            title = str(row["Objec_ Name"]) if pd.notna(row["Objec_ Name"]) else ""
            artist = truncate_medium(row["Artist_Name"]) if pd.notna(row["Artist_Name"]) else ""
            culture = str(row["Culture"]) if pd.notna(row["Culture"]) else ""
            date = str(row["Obj_Estimated_Date"]) if pd.notna(row["Obj_Estimated_Date"]) else ""
            medium = truncate_medium(row["Medium"]) if pd.notna(row["Medium"]) else ""
            desc = truncate_medium(row["Desc_Artiste"]) if pd.notna(row["Desc_Artiste"]) else ""
            url = row["Object_URL"] if pd.notna(row["Object_URL"]) else None

            st.markdown(f"### {title}")
            if artist:
                st.markdown(f"**{artist}**")
            meta_line = " — ".join(v for v in (culture, date) if v)
            if meta_line:
                st.write(meta_line)
            if medium:
                st.write(f"*{medium}*")
            if desc:
                st.write(desc)
            if url:
                st.markdown(f"[Voir sur le MET]({url})")

        st.divider()

@st.cache_data
def load_events_excel(filepath: str) -> pd.DataFrame:
    df = pd.read_excel(filepath)
    df.columns = df.columns.str.strip()
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].str.strip()
    return df

def render_single_event(row: dict, n_photos: int = 4):
    """Page d'un évènement/exposition unique (une ligne du fichier events) :
    description à gauche (resserrée), boîte de fidélité mise en avant à
    droite, puis galerie de photos liées à la Culture ou l'Artiste concerné."""
    import html

    theme = row.get("Thèmatique")
    event_type = row.get("Type")
    type_expo = row.get("Type Expo")
    date_debut = row.get("date début")
    date_fin = row.get("date fin")
    inscription = row.get("Inscription")
    presentation = row.get("Présentation")

    col_left, col_right = st.columns([1, 1])

    with col_left:
        st.title(str(theme))
        st.write(f"Type : {event_type}")
        st.write(f"Type Expo : {type_expo}")

        date_line = f"Du {date_debut:%d/%m/%Y}" if pd.notna(date_debut) else ""
        if pd.notna(date_fin):
            date_line += f" au {date_fin:%d/%m/%Y}"
        if date_line:
            st.write(date_line)

        st.write(f"Inscription : {inscription}")

        if pd.notna(presentation) and str(presentation).strip():
            st.write(truncate_text(str(presentation), max_len=160))
        else:
            st.write("_Présentation à venir._")

    with col_right:
        render_loyalty_invite_box(event_type)

    df = st.session_state.df

    if type_expo == "Culture":
        related = df[df["Culture"].astype(str).str.contains(str(theme), case=False, na=False)]
    else:
        related = df[df["Artist_Name"].astype(str).str.contains(str(theme), case=False, na=False)]

    related = related[related["Object_URL"].notna()].head(n_photos).reset_index(drop=True)

    if related.empty:
        st.write("Pas de photo disponible pour ce thème.")
    else:
        apply_photo_frame_style()
        cards = []
        for j in range(len(related)):
            r = related.iloc[j]
            image_url = get_primary_image(r["Object_ID"])
            caption = html.escape(str(r["Objec_ Name"])) if pd.notna(r["Objec_ Name"]) else ""
            medium = html.escape(truncate_medium(r["Medium"])) if pd.notna(r["Medium"]) else ""
            image_html = f'<img src="{image_url}" />' if image_url else "<p>Pas d'image</p>"
            cards.append(
                f'<div>{image_html}<p class="caption">{caption}</p>'
                f'<p class="medium">{medium}</p></div>'
            )
        gallery_html = '<div class="photo-frame">' + "".join(cards) + "</div>"
        st.markdown(gallery_html, unsafe_allow_html=True)

    st.divider()
    render_loyalty_results(event_type)


# ============================================================================
# Moteur de recommandation piloté par le ML (prompt v0.4, section 18.6 révisée)
# ============================================================================
#
# Story telling en 3 actes :
#   1. Collecte    : le Survey capte des données déclaratives à chaque visite.
#   2. Compilation  : un modèle ML (arbre de décision, entraîné ici même) déduit
#      une probabilité d'engagement culturel ("Initié-like") à partir du
#      comportement observable — au lieu de relire tel quel le Profil déclaré.
#   3. Proposition  : si l'email saisi sur le site est reconnu dans le Survey,
#      le score du modèle oriente 3 choix (Newsletter / Gold / Platinium),
#      avec le plus pertinent mis en avant.
#
# Volume de données actuellement modeste (1176 lignes) : ce dispositif est une
# preuve de concept, à valider en conditions réelles par un test A/B
# (proposition pilotée par le modèle vs proposition aléatoire) avant tout
# déploiement — cf. analyse_survey.py, section 18.

SEUIL_PLATINIUM = 0.6
SEUIL_GOLD = 0.3


@st.cache_data
def load_survey_csv(filepath: str) -> pd.DataFrame:
    """Charge MET_Survey_v0_4.csv en gardant les champs vides volontaires
    (ex. Email non renseigné) comme chaînes vides plutôt que NaN."""
    df = pd.read_csv(filepath, keep_default_na=False)
    return df


def find_visitor_by_email(email: str, survey_df: pd.DataFrame):
    """Retourne la ligne du survey correspondant à cet email (ou None si
    l'email est vide ou non reconnu)."""
    if not email or not email.strip():
        return None
    email = email.strip().lower()
    match = survey_df[survey_df["Email"].str.lower() == email]
    if match.empty:
        return None
    return match.iloc[0]


class _DecisionTreeBinary:
    """Arbre de décision maison (CART, impureté de Gini), identique à celui
    de analyse_ml.py — porté ici pour être utilisable directement par l'app
    Streamlit, sans dépendance à scikit-learn/scipy (cf. blocage Windows
    rencontré en cours de projet)."""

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
        import numpy as np
        self.columns_ = list(X.columns)
        X = X.to_numpy(dtype=float)
        y = np.asarray(y, dtype=float)
        self.tree_ = self._build(X, y, depth=0)
        return self

    def _build(self, X, y, depth):
        import numpy as np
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


def _build_training_matrix(df: pd.DataFrame):
    """Construit la matrice de features (dummies 0/1) à partir de colonnes
    comportementales communes au Survey ET au log A/B test — factorisé pour
    servir à l'entraînement du modèle v1 comme du modèle v2."""
    dept_origine_objet = pd.get_dummies(
        df[["Department", "Origine", "Objet_visite", "Type_exposition"]], drop_first=True
    ).astype(int)
    avis_dummies = pd.get_dummies(df["Avis"], prefix="Avis", drop_first=True).astype(int)
    return pd.concat([dept_origine_objet, avis_dummies], axis=1)


AB_LOG_COLUMNS = [
    "email_hash", "date", "groupe", "proba_v1", "proposition_affichee", "choix_clique",
    "Department", "Origine", "Objet_visite", "Avis", "Type_exposition",
]


def assign_ab_group(email: str) -> str:
    """Assignation stable et déterministe au groupe Modèle/Témoin, par hash de
    l'email — un même visiteur reste toujours dans le même groupe, sans avoir
    besoin de le stocker ailleurs que dans le log lui-même."""
    h = hashlib.md5(email.strip().lower().encode()).hexdigest()
    return "Modèle" if int(h[-1], 16) % 2 == 0 else "Témoin"


def _rule_based_proposal(visitor_row) -> str:
    """Proposition du groupe Témoin : un score de fidélisation basé sur des
    RÈGLES MÉTIER explicites que nous avons définies (aucun Machine Learning
    ici) — repris du score d'assiduité de analyse_survey.py (section 11) :
      +2 si Nb_visites == 'Régulier'         +1 si Nb_visites == '> 10 fois'
      +2 si Profil == 'Initié'
      +1 si Venu_pour_artiste == 'Yes'       +1 si Decouvert_artiste == 'Yes'
      +1 si Longueur_commentaire == 'Long'   +1 si Email renseigné
    Seuils : score >= 5 -> Platinium, score >= 3 -> Gold, sinon Newsletter.
    C'est ce score, PAS un modèle appris, qui pilote la proposition du groupe
    Témoin — le test A/B compare ainsi 'notre modèle ML' à 'nos règles métier',
    pas 'notre modèle' à 'du hasard'."""
    score = 0
    score += 2 if visitor_row.get("Nb_visites") == "Régulier" else 1 if visitor_row.get("Nb_visites") == "> 10 fois" else 0
    score += 2 if visitor_row.get("Profil") == "Initié" else 0
    score += 1 if visitor_row.get("Venu_pour_artiste") == "Yes" else 0
    score += 1 if visitor_row.get("Decouvert_artiste") == "Yes" else 0
    score += 1 if visitor_row.get("Longueur_commentaire") == "Long" else 0
    score += 1 if visitor_row.get("Email", "") != "" else 0

    if score >= 5:
        return "Platinium"
    elif score >= 3:
        return "Gold"
    else:
        return "Newsletter"


def log_ab_test_interaction(ab_log_path: str, email: str, groupe: str, proba_v1: float,
                             proposition_affichee: str, choix_clique: str, visitor_row):
    """Ajoute une ligne au log A/B test (fichier persistant sur disque, pas en
    mémoire Streamlit) — c'est ce fichier qui permettra le réentraînement du
    modèle v2, et qui survit aux redémarrages de l'application."""
    row = {
        "email_hash": hashlib.sha256(email.strip().lower().encode()).hexdigest()[:16],
        "date": pd.Timestamp.now().isoformat(timespec="seconds"),
        "groupe": groupe,
        "proba_v1": round(float(proba_v1), 4),
        "proposition_affichee": proposition_affichee,
        "choix_clique": choix_clique,
        "Department": visitor_row.get("Department"),
        "Origine": visitor_row.get("Origine"),
        "Objet_visite": visitor_row.get("Objet_visite"),
        "Avis": visitor_row.get("Avis"),
        "Type_exposition": visitor_row.get("Type_exposition"),
    }
    file_exists = os.path.isfile(ab_log_path)
    os.makedirs(os.path.dirname(ab_log_path), exist_ok=True)
    # BOM ajouté seulement à la création (Excel affiche alors correctement les
    # accents) ; les ajouts suivants restent en utf-8 simple pour ne pas
    # réinsérer un BOM au milieu du fichier à chaque écriture.
    encoding = "utf-8" if file_exists else "utf-8-sig"
    with open(ab_log_path, "a", encoding=encoding, newline="") as f:
        writer = csv.DictWriter(f, fieldnames=AB_LOG_COLUMNS)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


@st.cache_resource
def get_active_model(_survey_df: pd.DataFrame, ab_log_path: str, min_rows: int = 30):
    """Décide et entraîne le modèle actif au démarrage de l'application :
    - modèle v2 (comportement réel observé via le site) si le log A/B test
      contient au moins `min_rows` interactions exploitables (choix_clique
      renseigné) ;
    - sinon, repli sur le modèle v1 (Profil déclaré dans le Survey, démarrage
      à froid).
    Le cache est propre au process Streamlit en cours : il est donc
    automatiquement réévalué à chaque redémarrage (`streamlit run ...`), sans
    action manuelle — un réentraînement effectué pendant une session (log
    enrichi) devient actif dès le prochain redémarrage."""
    if ab_log_path and os.path.isfile(ab_log_path):
        log = pd.read_csv(ab_log_path)
        log = log.dropna(subset=["choix_clique", "Department", "Origine", "Objet_visite", "Avis", "Type_exposition"])
        if len(log) >= min_rows:
            X = _build_training_matrix(log)
            y = log["choix_clique"].isin(["Gold", "Platinium"]).astype(int)
            tree = _DecisionTreeBinary(max_depth=4, min_samples_split=max(10, min_rows // 3))
            tree.fit(X, y)
            return tree, list(X.columns), "v2 (comportement réel)", len(log)

    X = _build_training_matrix(_survey_df)
    y = (_survey_df["Profil"] == "Initié").astype(int)
    tree = _DecisionTreeBinary(max_depth=4, min_samples_split=20)
    tree.fit(X, y)
    return tree, list(X.columns), "v1 (démarrage à froid, Profil déclaré)", len(_survey_df)


def _build_feature_vector(visitor_row, feature_columns):
    """Construit, pour un visiteur donné, le même vecteur de features (0/1)
    que celui utilisé à l'entraînement, à partir de ses réponses au survey."""
    vec = pd.Series(0, index=feature_columns, dtype=float)
    prefixes = {
        "Department_": visitor_row.get("Department"),
        "Origine_": visitor_row.get("Origine"),
        "Objet_visite_": visitor_row.get("Objet_visite"),
        "Type_exposition_": visitor_row.get("Type_exposition"),
        "Avis_": visitor_row.get("Avis"),
    }
    for col in feature_columns:
        for prefix, value in prefixes.items():
            if col.startswith(prefix) and col[len(prefix):] == value:
                vec[col] = 1
    return vec


def predict_engagement_proba(visitor_row, survey_df: pd.DataFrame, ab_log_path: str):
    """Probabilité (0 à 1) que ce visiteur soit 'Initié-like' (ou converti
    Gold/Platinium si le modèle v2 est actif), calculée par le modèle ML actif
    — c'est cette valeur qui pilote la proposition de fidélité, jamais une
    colonne Profil relue telle quelle. Retourne (proba, version_modele, n_lignes_entrainement)."""
    tree, feature_columns, version, n_rows = get_active_model(survey_df, ab_log_path)
    vec = _build_feature_vector(visitor_row, feature_columns)
    proba = tree.predict_proba_row(vec)
    return proba, version, n_rows


def render_recommended_artworks(visitor_row):
    """Galerie d'œuvres du MET liées au Département (et si possible à
    l'artiste cité/découvert) de ce visiteur."""
    import html

    st.markdown("### Œuvres qui pourraient vous intéresser")
    met_df = st.session_state.get("df")
    dept = visitor_row.get("Department")
    artist_pref = visitor_row.get("artist_named") or visitor_row.get("discovered_artist")

    subset = met_df[met_df["Department"] == dept]
    if artist_pref:
        subset_artist = subset[
            subset["Artist_Name"].astype(str).str.contains(str(artist_pref), case=False, na=False, regex=False)
        ]
        if not subset_artist.empty:
            subset = subset_artist
    subset = subset[subset["Object_URL"].notna()].head(6).reset_index(drop=True)

    if subset.empty:
        st.write("Pas d'œuvre disponible pour le moment.")
        return

    apply_photo_frame_style()
    cards = []
    for _, r in subset.iterrows():
        image_url = get_primary_image(r["Object_ID"])
        title = html.escape(str(r["Objec_ Name"])) if pd.notna(r["Objec_ Name"]) else ""
        artist = html.escape(str(r["Artist_Name"])) if pd.notna(r["Artist_Name"]) else ""
        image_html = f'<img src="{image_url}" />' if image_url else "<p>Pas d'image</p>"
        cards.append(f'<div>{image_html}<p class="caption">{title}</p><p class="author">{artist}</p></div>')
    st.markdown('<div class="photo-frame">' + "".join(cards) + "</div>", unsafe_allow_html=True)


def render_offres(events_df: pd.DataFrame, type_offre: str, niveau: str):
    st.markdown(f"### Nos offres {niveau}")
    offres = events_df[(events_df["Type"] == type_offre) & (events_df["Niveau_offre"] == niveau)]
    if offres.empty:
        st.write("Aucune offre disponible pour le moment dans cette catégorie.")
    for _, row in offres.iterrows():
        with st.container(border=True):
            st.markdown(f"**{row['Thèmatique']}**  ·  {row['Type Expo']}")
            date_debut, date_fin = row.get("date début"), row.get("date fin")
            if pd.notna(date_debut):
                date_line = f"Du {date_debut:%d/%m/%Y}"
                if pd.notna(date_fin):
                    date_line += f" au {date_fin:%d/%m/%Y}"
                st.caption(date_line)
            st.write(row.get("Présentation", ""))


def render_loyalty_invite_box(type_offre: str):
    """Boîte d'identification compacte et mise en avant (bordure, argumentaire
    marketing court), pensée pour être placée en haut de page, par exemple en
    colonne à droite d'une description. Ne fait QUE capturer l'email — les
    résultats (offres, œuvres) sont affichés séparément par
    render_loyalty_results(), une fois l'email validé."""
    with st.container(border=True):
        st.markdown("#### 🎁 Vous êtes déjà venu(e) ?")
        st.write(
            "Identifiez-vous pour découvrir votre programme de fidélité MET : accueil "
            "personnalisé, présentation par nos experts pour les initiés, réponses à vos "
            "questions, dans un cadre feutré et exceptionnel."
        )
        email_input = st.text_input(
            "Votre email",
            key="loyalty_email_input",
            placeholder="votre.email@exemple.test",
        )
        if st.button("Valider", key="loyalty_valider"):
            st.session_state["loyalty_email"] = email_input
            st.session_state.pop("loyalty_choice", None)

        if st.session_state.get("loyalty_email"):
            st.caption("⬇️ Votre offre personnalisée s'affiche plus bas sur cette page.")


def render_loyalty_results(type_offre: str):
    """Affiche, à partir de l'email déjà saisi via render_loyalty_invite_box :
    - si reconnu dans le Survey, assigne un groupe A/B (Modèle/Témoin, stable
      par hash email) et calcule via le modèle ML actif (v1 ou v2 selon
      l'historique disponible) sa probabilité d'engagement culturel ;
    - propose 3 choix (Newsletter / Gold / Platinium) — le plus pertinent mis
      en avant pour le groupe Modèle (seuils : >=60% Platinium, 30-60% Gold,
      <30% Newsletter), un score par règles métier -- non-ML -- pour le groupe
      Témoin, afin de permettre la comparaison A/B ;
    - journalise chaque interaction dans ab_test_log.csv (fichier persistant,
      survit aux redémarrages de l'application) ;
    - affiche les offres correspondant au choix retenu, et une galerie
      d'œuvres personnalisée."""
    email_val = st.session_state.get("loyalty_email", "")
    survey_df = st.session_state.get("survey_df")
    ab_log_path = st.session_state.get("ab_log_file")
    visitor = find_visitor_by_email(email_val, survey_df) if (email_val and survey_df is not None) else None

    niveau_actif = "Standard"

    if email_val and visitor is None:
        st.info("Email non reconnu — voici nos offres Standard.")

    elif visitor is not None:
        try:
            groupe = assign_ab_group(email_val)
            proba, version_modele, n_rows = predict_engagement_proba(visitor, survey_df, ab_log_path)

            if proba >= SEUIL_PLATINIUM:
                recommande_modele = "Platinium"
            elif proba >= SEUIL_GOLD:
                recommande_modele = "Gold"
            else:
                recommande_modele = "Newsletter"

            # Modèle vs scoring par règles : toujours calculer les deux, pour pouvoir les
            # comparer côte à côte à des fins de démonstration (l'intérêt du ML se voit
            # justement en le confrontant systématiquement au scoring basique).
            recommande_regles = _rule_based_proposal(visitor)
            recommande = recommande_modele if groupe == "Modèle" else recommande_regles

            pitch_elite_met = {
                "Newsletter": "📰 **Notre offre pour vous : la newsletter mensuelle Elite MET** — restez "
                              "informé(e) de toute notre actualité culturelle.",
                "Gold": "🥇 **Notre offre pour vous : Gold, programme Elite MET** — 4 prestations "
                        "exclusives pour cette année.",
                "Platinium": "💎 **Notre offre pour vous : Platinium, programme Elite MET** — 10 "
                             "prestations exclusives pour cette année.",
            }

            with st.container(border=True):
                st.markdown(pitch_elite_met[recommande])
                st.write("")

                st.success(
                    f"Bienvenue ! D'après votre profil de visite (probabilité d'engagement culturel "
                    f"estimée par notre modèle : {proba:.0%}), voici ce que nous vous proposons :"
                )
                st.caption(f"Modèle actif : {version_modele} — entraîné sur {n_rows} ligne(s).")
                st.write("")

                pilote = "modèle ML" if groupe == "Modèle" else "scoring par règles métier"
                st.info(
                    f"🎯 **Démonstration ML vs règles métier** — pour ce visiteur, le modèle ML "
                    f"propose **{recommande_modele}**, notre scoring par règles métier (non-ML) "
                    f"propose **{recommande_regles}**. C'est ici le **{pilote}** qui pilote l'offre "
                    f"affichée (groupe A/B : **{groupe}**)."
                )

            labels = {
                "Newsletter": "📰 Recevoir la newsletter mensuelle",
                "Gold": "🥇 Devenir membre Gold (4 prestations)",
                "Platinium": "💎 Devenir membre Platinium (10 prestations)",
            }
            cols = st.columns(3)
            for key, col in zip(labels, cols):
                texte = labels[key] + ("  ⭐" if key == recommande else "")
                if col.button(texte, key=f"choix_{key}"):
                    st.session_state["loyalty_choice"] = key
                    if ab_log_path:
                        try:
                            log_ab_test_interaction(ab_log_path, email_val, groupe, proba, recommande, key, visitor)
                        except (PermissionError, OSError):
                            st.warning(
                                "Choix bien pris en compte, mais l'enregistrement dans le journal a échoué "
                                "(le fichier ab_test_log.csv est probablement ouvert dans Excel — ferme-le "
                                "puis réessaie pour que l'interaction soit journalisée)."
                            )

            choix = st.session_state.get("loyalty_choice")
            if choix:
                st.write(f"Choix enregistré pour cette session : **{labels[choix]}**")
                niveau_actif = choix if choix in ("Gold", "Platinium") else "Standard"
        except Exception as e:
            st.warning(
                f"Impossible de calculer une recommandation personnalisée pour le moment "
                f"({type(e).__name__}). Voici nos offres Standard en attendant."
            )

    events_df = st.session_state.events_df
    render_offres(events_df, type_offre, niveau_actif)

    if visitor is not None:
        render_recommended_artworks(visitor)


def render_loyalty_gate_and_offers(type_offre: str):
    """Version 'tout en un', pour les pages qui n'ont pas besoin d'une mise en
    page en colonnes (ex. la page 'Découvrir') : boîte d'identification puis
    résultats, l'un en dessous de l'autre."""
    render_loyalty_invite_box(type_offre)
    render_loyalty_results(type_offre)


def render_offres_landing_page(page_title: str, type_offre: str):
    """Page d'accueil pour 'Expositions Temporaires' ou 'Evènements' : portail
    email + programme de fidélité piloté par le modèle ML + offres + œuvres
    recommandées, filtré sur le Type d'offre concerné."""
    st.title(page_title)
    render_loyalty_gate_and_offers(type_offre)


def render_procedures_exploitation():
    """Page 'Procédures d'exploitation' — distincte de la phase projet (Admin) :
    destinée à la personne qui exploite le site au quotidien (ex. côté
    Marketing), sans avoir besoin d'accès technique. Mode opératoire du
    moteur de recommandation + repères de lecture (Chi², groupes A/B)."""
    st.title("Procédures d'exploitation")
    st.caption("Phase d'exploitation du site — distincte de la phase projet (voir page Admin).")

    st.markdown("""
### Objet de la procédure

Cette procédure décrit comment exploiter et surveiller le moteur de recommandation du
site (programme de fidélité Newsletter / Gold / Platinium) : relancer le tableau de bord
KPIs, et lire correctement ses résultats.

**Qui reçoit quoi ?**
- **Groupe Modèle** : proposition pilotée par le modèle de Machine Learning (arbre de décision).
- **Groupe Témoin** : proposition issue d'un score de règles métier (non-ML), défini par nous —
  **pas** une proposition aléatoire. Le test compare donc « notre modèle ML » à « nos règles
  métier », pas « notre modèle » à « du hasard ».

Le tableau de bord s'appuie sur un test statistique appelé **Chi²**, comparé à un **seuil
critique** (valeur de référence à ne pas dépasser en dessous de laquelle l'écart n'est pas
fiable). Une fois l'analyse "KPIs A/B Test" lancée (voir mode opératoire ci-dessous), les
deux valeurs — Chi² et seuil critique — apparaissent ensemble dans le rapport affiché,
section **"3. Test statistique (Chi²)"** (ligne "Chi² = ..." et ligne "Seuil critique...").
Le chapitre "Repère — c'est quoi le Chi² ?" plus bas explique comment comparer les deux.

---

### Mode opératoire — Relancer les KPIs A/B Test

**1. Fermer et supprimer l'ancien journal**
- Fermer `ab_test_log.csv` s'il est ouvert dans Excel (sinon suppression impossible, fichier verrouillé).
- Supprimer le fichier : `09_Data/ab_test_log.csv`

**2. Vérifier que les scripts sont à jour** dans `10_Dev/03 - Analyse des données/` :
`utils.py` (dans `utils/`), `simulate_ab_test_traffic.py`, `analyse_ab_test.py`, `analyse_ml.py`.

**3. Regénérer le journal (simulation)** — terminal dans `10_Dev/03 - Analyse des données/` :
```
python simulate_ab_test_traffic.py 60
```
Le nombre `60` est le nombre d'interactions simulées, ajustable librement.

**4. Vérifier le tableau de bord** : aller dans Admin → "KPIs A/B Test".

---

### Repère — c'est quoi le Chi² ?

Le **Chi²** (« khi-deux ») est un test statistique qui répond à une question simple :
l'écart observé entre le groupe **Modèle** et le groupe **Témoin** est-il réel, ou
pourrait-il n'être qu'un hasard de tirage sur ce volume de données ?

Le **seuil critique** est la valeur de référence à laquelle on compare le Chi² pour trancher
cette question — un chiffre fixe calculé une fois pour toutes selon le nombre de groupes
comparés (ex. 3,841 pour 2 groupes), affiché juste à côté du Chi² dans le rapport.

**Comment le lire :** plus le Chi² est élevé, plus l'écart a des chances d'être réel.
On le compare au seuil critique :

- **Chi² au-dessus du seuil** → l'écart est jugé statistiquement significatif : le
  résultat peut raisonnablement être utilisé pour décider (ex. généraliser la
  proposition du modèle ML à tous les visiteurs).
- **Chi² en dessous du seuil** → l'écart n'est pas encore fiable : il faut accumuler
  plus d'interactions avant de conclure, sous peine de baser une décision marketing
  sur du bruit statistique plutôt que sur un vrai effet.

**En résumé pour un usage marketing :** ne pas se fier au seul pourcentage de
conversion (« Modèle 60% vs Témoin 53% ») sans regarder le verdict du Chi² —
un écart de quelques points peut sembler encourageant à l'œil, tout en restant,
statistiquement, un simple coup de dé tant que le volume de données est faible.
""")
