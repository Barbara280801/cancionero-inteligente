# services/spotify_service.py

import requests, random
from spotipy import Spotify
from spotipy.oauth2 import SpotifyOAuth
from config import Config

CLIENT_ID = Config.SPOTIPY_CLIENT_ID
CLIENT_SECRET = Config.SPOTIPY_CLIENT_SECRET
REDIRECT_URI = Config.SPOTIPY_REDIRECT_URI

sp_oauth = SpotifyOAuth(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    redirect_uri=REDIRECT_URI,
    scope='user-read-private user-read-email'
)

# NUEVO: función que encapsula la obtención de token (para importar como get_token)
def get_token():
    token_info = sp_oauth.get_cached_token()
    if token_info and not sp_oauth.is_token_expired(token_info):
        return token_info['access_token']
    else:
        auth_url = sp_oauth.get_authorize_url()
        print(f"Visita esta URL para autorizar: {auth_url}")
        code = input("Ingresa el código de redirección: ")
        token_info = sp_oauth.get_access_token(code)
        return token_info['access_token']

def get_authorize_url():
    return sp_oauth.get_authorize_url()

def get_token_from_code(code):
    return sp_oauth.get_access_token(code)

def get_token_valid(token_info):
    if not token_info["data"]:
        return None
    if sp_oauth.is_token_expired(token_info["data"]):
        token_info["data"] = sp_oauth.refresh_access_token(token_info["data"]['refresh_token'])
    return token_info["data"]['access_token']

def get_genres(token):
    url = "https://api.spotify.com/v1/recommendations/available-genre-seeds"
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(url, headers=headers)
    return r.json().get("genres", []) if r.status_code == 200 else ["pop", "rock", "latin"]

def search_tracks(genero, token):
    sp = Spotify(auth=token)
    offset = random.randint(0, 1000)
    res = sp.search(q=f'genre:{genero}', type='track', limit=10, offset=offset)
    tracks = res.get('tracks', {}).get('items', [])

    canciones = []
    for track in tracks:
        canciones.append({
            'nombre': track['name'],
            'artista': track['artists'][0]['name'] if track['artists'] else 'Desconocido',
            'preview': track['preview_url'],
            'imagen': track['album']['images'][0]['url'] if track['album']['images'] else '',
            'id': track['id']
        })

    return canciones

def get_audio_features(track_id, token):
    url = f"https://api.spotify.com/v1/audio-features/{track_id}"
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(url, headers=headers)
    return r.json() if r.status_code == 200 else {}
