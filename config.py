
# config.py

import os

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "mi_clave_secreta")
    SPOTIPY_CLIENT_ID = os.environ.get("SPOTIPY_CLIENT_ID", "5a87e4dec82447c2bef01806f361db13")
    SPOTIPY_CLIENT_SECRET = os.environ.get("SPOTIPY_CLIENT_SECRET", "3a1ad90bdc6048028b2ce6f17a062223")
    SPOTIPY_REDIRECT_URI = os.environ.get("SPOTIPY_REDIRECT_URI", "http://127.0.0.1:8000/callback")
    CHROMA_DB_PATH = os.path.join(os.getcwd(), "cancionero_db", "chroma.sqlite3")
