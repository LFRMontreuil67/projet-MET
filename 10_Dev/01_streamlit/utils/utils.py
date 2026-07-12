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
    toutes les infos brutes + galerie de photos liées à la Culture ou
    l'Artiste concerné (même format que la page album)."""
    import html

    theme = row.get("Thèmatique")
    event_type = row.get("Type")
    type_expo = row.get("Type Expo")
    date_debut = row.get("date début")
    date_fin = row.get("date fin")
    inscription = row.get("Inscription")
    presentation = row.get("Présentation")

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
        st.write(str(presentation))
    else:
        st.write("_Présentation à venir._")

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


# ============================================================================
# Moteur de recommandation basique (prompt v0.4, section 18.6)
# ============================================================================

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


def render_email_gate_and_recommendations(niveau_cible: str, type_offre: str, events_df: pd.DataFrame):
    """Portail affiché en haut des pages 'Expositions Temporaires' / 'Evènements' :
    - demande l'email du visiteur ;
    - si reconnu dans le survey, affiche les offres de niveau `niveau_cible`
      ('Gold' ou 'Platinium') au lieu des offres 'Standard' ;
    - affiche en plus une petite galerie d'œuvres du MET liées au Département
      (et si possible à l'artiste cité/découvert) de ce visiteur.
    `events_df` est déjà filtré sur 'Exposition temporaire' ou 'Evènements'."""
    import html

    st.subheader("Vous êtes déjà venu(e) ? Identifiez-vous")
    st.write(
        f"Renseignez l'email utilisé lors d'un précédent survey pour débloquer nos offres "
        f"{niveau_cible} et découvrir des œuvres sélectionnées pour vous."
    )

    col_email, col_btn = st.columns([3, 1])
    email_input = col_email.text_input("Email", key=f"email_input_{niveau_cible}", label_visibility="collapsed",
                                        placeholder="votre.email@exemple.test")
    valider = col_btn.button("Valider", key=f"valider_{niveau_cible}")

    state_key = f"visitor_email_{niveau_cible}"
    if valider:
        st.session_state[state_key] = email_input

    email_val = st.session_state.get(state_key, "")
    survey_df = st.session_state.get("survey_df")
    visitor = find_visitor_by_email(email_val, survey_df) if (email_val and survey_df is not None) else None

    if email_val and visitor is None:
        st.info("Email non reconnu — voici nos offres Standard.")
    elif visitor is not None:
        st.success(f"Bienvenue ! En tant que visiteur reconnu, vous avez accès à nos offres {niveau_cible}.")

    niveau_a_afficher = niveau_cible if visitor is not None else "Standard"

    st.markdown(f"### Nos offres {niveau_a_afficher}")
    offres = events_df[events_df["Niveau_offre"] == niveau_a_afficher]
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

    if visitor is not None:
        st.markdown("### Œuvres qui pourraient vous intéresser")
        met_df = st.session_state.get("df")
        dept = visitor.get("Department")
        artist_pref = visitor.get("artist_named") or visitor.get("discovered_artist")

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
        else:
            apply_photo_frame_style()
            cards = []
            for _, r in subset.iterrows():
                image_url = get_primary_image(r["Object_ID"])
                title = html.escape(str(r["Objec_ Name"])) if pd.notna(r["Objec_ Name"]) else ""
                artist = html.escape(str(r["Artist_Name"])) if pd.notna(r["Artist_Name"]) else ""
                image_html = f'<img src="{image_url}" />' if image_url else "<p>Pas d'image</p>"
                cards.append(
                    f'<div>{image_html}<p class="caption">{title}</p>'
                    f'<p class="author">{artist}</p></div>'
                )
            st.markdown('<div class="photo-frame">' + "".join(cards) + "</div>", unsafe_allow_html=True)


def render_offres_landing_page(page_title: str, type_offre: str, niveau_cible: str):
    """Page d'accueil pour 'Expositions Temporaires' ou 'Evènements' : portail
    email + offres + œuvres recommandées, filtré sur le Type d'offre concerné."""
    st.title(page_title)
    events_df = st.session_state.events_df
    filtered = events_df[events_df["Type"] == type_offre]
    render_email_gate_and_recommendations(niveau_cible, type_offre, filtered)
