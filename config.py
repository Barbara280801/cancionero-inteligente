
# config.py

import os

from dotenv import load_dotenv

load_dotenv()


def _requerido(nombre):
    valor = os.environ.get(nombre)
    if not valor:
        raise RuntimeError(
            f"Falta la variable de entorno {nombre}. "
            "Copiar .env.example como .env y rellenarlo con las credenciales de Spotify."
        )
    return valor


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "mi_clave_secreta")
    SPOTIPY_CLIENT_ID = _requerido("SPOTIPY_CLIENT_ID")
    SPOTIPY_CLIENT_SECRET = _requerido("SPOTIPY_CLIENT_SECRET")
    SPOTIPY_REDIRECT_URI = os.environ.get(
        "SPOTIPY_REDIRECT_URI", "http://127.0.0.1:8000/callback"
    )
    CHROMA_DB_PATH = os.path.join(os.getcwd(), "cancionero_db", "chroma.sqlite3")

    # Reutiliza en disco los resultados ya consultados para no gastar la cuota
    # de peticiones durante el desarrollo. Debe valer 0 en producción.
    MODO_DESARROLLO = os.environ.get("MODO_DESARROLLO", "0") == "1"
