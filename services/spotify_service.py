# services/spotify_service.py

import json
import random
from pathlib import Path

import requests
from spotipy import Spotify
from spotipy.cache_handler import MemoryCacheHandler
from spotipy.exceptions import SpotifyException
from spotipy.oauth2 import SpotifyClientCredentials

from config import Config

CLIENT_ID = Config.SPOTIPY_CLIENT_ID
CLIENT_SECRET = Config.SPOTIPY_CLIENT_SECRET


class ServicioNoDisponible(Exception):
    """El proveedor externo no puede atender la consulta en este momento."""


# --------------------------------------------------------------------------
# Almacén local de consultas (solo desarrollo)
# --------------------------------------------------------------------------
# Cada consulta nueva se guarda en disco y se reutiliza en adelante. Permite
# trabajar sobre la aplicación sin gastar la cuota de peticiones, que en modo
# Development es reducida y compartida. En producción debe estar desactivado:
# el requisito RF-11 exige que los resultados varíen contra el catálogo real.
ARCHIVO_CACHE = Path(__file__).resolve().parent.parent / "cache_busquedas.json"
TAMANO_POZO = 50  # canciones que se guardan por consulta


def _cache_leer():
    if not ARCHIVO_CACHE.exists():
        return {}
    try:
        return json.loads(ARCHIVO_CACHE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _cache_escribir(datos):
    ARCHIVO_CACHE.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8"
    )

# Flujo Client Credentials: la app se autentica a sí misma, sin usuario.
# La búsqueda de canciones no necesita datos personales de nadie, así que no
# hace falta login. Además evita la lista blanca de 25 usuarios que Spotify
# impone a las apps en modo Development sobre los tokens de usuario.
# El token se guarda solo en memoria. Por omisión Spotipy lo escribe en un
# archivo .cache, y ese archivo sobrevive a un cambio de credenciales: seguía
# usándose el token de la aplicación anterior, con su cuota ya agotada.
_credentials = SpotifyClientCredentials(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    cache_handler=MemoryCacheHandler(),
)


def get_token():
    """Token de aplicación. Spotipy lo cachea en memoria y lo renueva solo."""
    return _credentials.get_access_token(as_dict=False)

# Spotify retiró /recommendations/available-genre-seeds en noviembre de 2024
# para las apps nuevas (devuelve 404), así que la lista va fija.
# Agrupados por familia para que el selector no sea una lista corrida.
GENEROS_POR_GRUPO = {
    "Latinos": ["latin", "salsa", "cumbia", "bolero", "tango"],
    "Populares": ["pop", "rock", "indie", "k-pop"],
    "Urbanos y negros": ["hip-hop", "r-n-b", "soul", "funk", "disco"],
    "Electrónica": ["electronic", "house", "techno"],
    "Intensos": ["metal", "punk"],
    "Caribeños": ["reggae", "ska"],
    "Clásicos y de raíz": ["classical", "jazz", "blues", "folk", "country"],
    "Bandas sonoras": ["anime", "soundtrack"],
}

# Lista plana, para validar y contar.
GENEROS = [g for grupo in GENEROS_POR_GRUPO.values() for g in grupo]


def get_genres(token):
    return GENEROS_POR_GRUPO

# Spotify no expone ningún dato emocional: retiró el endpoint audio-features
# (valence/energy) para las apps nuevas. Como aproximación, cada emoción aporta
# términos que se añaden a la consulta; Spotify los busca contra títulos,
# álbumes y listas, así que sesga los resultados aunque no los analice.
# Se prueban en orden y se usa el primero que devuelva resultados, porque una
# consulta demasiado específica puede no encontrar nada.
TERMINOS_EMOCION = {
    "felicidad": ["happy", "alegre", "fiesta", "upbeat"],
    "tristeza": ["sad", "triste", "melancolía", "slow"],
    "ira": ["angry", "hard", "heavy", "rage"],
    # "chillout" y no "chill", porque "chill" casaba con "Chili Peppers".
    "relajación": ["chillout", "relax", "calma", "suave"],
}


def _buscar(sp, consulta, limit):
    """Devuelve (tracks, total) para una consulta, con offset aleatorio válido."""
    if Config.MODO_DESARROLLO:
        cache = _cache_leer()
        pozo = cache.get(consulta)
        if pozo is not None:
            # Se sirve una muestra distinta en cada llamada, de modo que la
            # variedad de RF-11 se conserva sin consultar al proveedor.
            if not pozo:
                return [], 0
            muestra = random.sample(pozo, min(limit, len(pozo)))
            return muestra, len(pozo)

    total = _llamar(sp, consulta, limit=1)['tracks']['total']
    if total == 0:
        if Config.MODO_DESARROLLO:
            cache = _cache_leer()
            cache[consulta] = []
            _cache_escribir(cache)
        return [], 0

    # Spotify tope los resultados de una búsqueda por género (~100), así que el
    # offset se sortea dentro del rango real. Con un offset aleatorio fijo la
    # búsqueda volvía vacía casi siempre.
    pedidas = TAMANO_POZO if Config.MODO_DESARROLLO else limit
    offset = random.randint(0, max(0, total - pedidas))
    res = _llamar(sp, consulta, limit=min(pedidas, 50), offset=offset)
    items = res.get('tracks', {}).get('items', [])

    if Config.MODO_DESARROLLO:
        cache = _cache_leer()
        cache[consulta] = items
        _cache_escribir(cache)
        if items:
            return random.sample(items, min(limit, len(items))), total

    return items, total


def _llamar(sp, consulta, **kwargs):
    """Envuelve la llamada al proveedor y traduce sus fallos a un error propio.

    Sin esta traducción, un 429 dejaba la petición colgada: la biblioteca
    cliente respeta la cabecera Retry-After, que en modo Development puede
    superar las veinte horas, y el navegador quedaba cargando indefinidamente.
    """
    try:
        return sp.search(q=consulta, type='track', **kwargs)
    except SpotifyException as e:
        if e.http_status == 429:
            raise ServicioNoDisponible(
                "El servicio de música ha alcanzado su límite de consultas. "
                "Inténtalo de nuevo más tarde."
            ) from e
        raise ServicioNoDisponible(
            "El servicio de música no está disponible en este momento."
        ) from e
    except requests.RequestException as e:
        raise ServicioNoDisponible(
            "No se pudo contactar con el servicio de música."
        ) from e


def search_tracks(genero, token, emocion=None, limit=10):
    # retries=0 para que un 429 falle de inmediato en lugar de dormir el tiempo
    # que indique Retry-After; requests_timeout acota la espera de red.
    sp = Spotify(auth=token, retries=0, requests_timeout=10)
    base = f'genre:{genero}'

    # Se barajan para que no salga siempre el mismo término y los resultados
    # varíen entre búsquedas en lugar de repetir los mismos títulos literales.
    terminos = list(TERMINOS_EMOCION.get(emocion, []))
    random.shuffle(terminos)

    tracks = []
    for termino in terminos:
        tracks, _ = _buscar(sp, f'{base} {termino}', limit)
        if tracks:
            break

    # Si ningún término da resultados, se cae a la búsqueda por género a secas
    # antes que devolver una pantalla vacía.
    if not tracks:
        tracks, _ = _buscar(sp, base, limit)

    canciones = []
    for track in tracks:
        canciones.append({
            'nombre': track['name'],
            'artista': track['artists'][0]['name'] if track['artists'] else 'Desconocido',
            # Spotify dejó de exponer preview_url en las apps nuevas: puede
            # no venir en la respuesta, así que nunca se accede directo.
            'preview': track.get('preview_url'),
            'imagen': track['album']['images'][0]['url'] if track['album']['images'] else '',
            'id': track['id']
        })

    return canciones

def get_audio_features(track_id, token):
    url = f"https://api.spotify.com/v1/audio-features/{track_id}"
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(url, headers=headers)
    return r.json() if r.status_code == 200 else {}
