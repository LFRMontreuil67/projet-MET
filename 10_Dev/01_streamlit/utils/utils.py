import pandas as pd
import streamlit as st
import requests

FILES_DIR = "files"

@st.cache_data
def load_met_excel(filename: str) -> pd.DataFrame:
    filepath = FILES_DIR+"/"+filename
    df = pd.read_excel(filepath, dtype={"Object_ID": str, "Object _MET_ID": str})
    df.columns = df.columns.str.strip()
    return df
    
def get_primary_image(object_id):
    url = f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{object_id}"
    data = requests.get(url).json()
    return data.get("primaryImage") or data.get("primaryImageSmall")

def get_primary_image(object_id):
    url = f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{object_id}"
    data = requests.get(url).json()
    return data.get("primaryImage") or data.get("primaryImageSmall")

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
        </style>
        """,
        unsafe_allow_html=True,
    )