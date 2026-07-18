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
    total = sp.search(q=consulta, type='track', limit=1)['tracks']['total']
    if total == 0:
        return [], 0

    # Spotify tope los resultados de una búsqueda por género (~100), así que el
    # offset se sortea dentro del rango real. Con un offset aleatorio fijo la
    # búsqueda volvía vacía casi siempre.
    offset = random.randint(0, max(0, total - limit))
    res = sp.search(q=consulta, type='track', limit=limit, offset=offset)
    return res.get('tracks', {}).get('items', []), total


def search_tracks(genero, token, emocion=None, limit=10):
    sp = Spotify(auth=token)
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
