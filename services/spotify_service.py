# services/spotify_service.py

import requests, random
from spotipy import Spotify
from spotipy.oauth2 import SpotifyClientCredentials
from config import Config

CLIENT_ID = Config.SPOTIPY_CLIENT_ID
CLIENT_SECRET = Config.SPOTIPY_CLIENT_SECRET

# Flujo Client Credentials: la app se autentica a sí misma, sin usuario.
# La búsqueda de canciones no necesita datos personales de nadie, así que no
# hace falta login. Además evita la lista blanca de 25 usuarios que Spotify
# impone a las apps en modo Development sobre los tokens de usuario.
_credentials = SpotifyClientCredentials(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
)


def get_token():
    """Token de aplicación. Spotipy lo cachea en memoria y lo renueva solo."""
    return _credentials.get_access_token(as_dict=False)

# Spotify retiró /recommendations/available-genre-seeds en noviembre de 2024
# para las apps nuevas (devuelve 404), así que la lista va fija.
GENEROS = [
    "pop", "rock", "latin", "hip-hop", "r-n-b", "jazz", "blues",
    "classical", "electronic", "house", "techno", "indie", "metal", "punk",
    "salsa", "cumbia", "bolero", "folk", "country", "soul", "funk", "disco",
    "reggae", "ska", "tango", "k-pop", "anime", "soundtrack",
]


def get_genres(token):
    return GENEROS

def search_tracks(genero, token, limit=10):
    sp = Spotify(auth=token)
    consulta = f'genre:{genero}'

    # Spotify tope los resultados de una búsqueda por género (~100), así que
    # primero se consulta el total y luego se elige un offset dentro de rango.
    # Con un offset aleatorio fijo la búsqueda volvía vacía casi siempre.
    total = sp.search(q=consulta, type='track', limit=1)['tracks']['total']
    if total == 0:
        return []

    offset = random.randint(0, max(0, total - limit))
    res = sp.search(q=consulta, type='track', limit=limit, offset=offset)
    tracks = res.get('tracks', {}).get('items', [])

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
