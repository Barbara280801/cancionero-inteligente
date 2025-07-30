# controllers/routes.py
import json
from services.spotify_service import get_authorize_url
from services.spotify_service import get_token_from_code
from flask import Blueprint, redirect, render_template, request

from services.spotify_service import (
    get_token,
    get_authorize_url,
    get_token_from_code,
    search_tracks,
    get_audio_features,
    get_genres
)


main = Blueprint('main', __name__)

@main.route('/')
def index():
    auth_url = get_authorize_url()
    return render_template('base.html', auth_url=auth_url)

@main.route('/callback')
def callback():
    code = request.args.get('code')
    token_info = get_token_from_code(code)
    request.environ['token_info'] = token_info
    return redirect('/seleccionar')

@main.route('/seleccionar')
def seleccionar():
    token = get_token()
    if not token:
        return redirect("/")
    
    generos = get_genres(token)
    return render_template('seleccionar.html', generos=generos)

@main.route('/buscar', methods=['POST'])
def buscar():
    genero = request.form.get('genero')
    emocion = request.form.get('emocion')

    token = get_token()
    if not token:
        return redirect("/")

    canciones_raw = search_tracks(genero, token)
    canciones = []

    for cancion in canciones_raw:
        print(cancion)  # claves reales

        features = get_audio_features(cancion['id'], token)

        # Agregar emoción y URL de Spotify a cada canción
        cancion['emocion'] = emocion
        cancion['spotify_url'] = f"https://open.spotify.com/track/{cancion['id']}"

        print("------ DEBUG cancion completa ------")
        print(json.dumps(cancion, indent=2, ensure_ascii=False))

        canciones.append(cancion)

    return render_template("buscar.html", canciones=canciones, genero=genero, emocion=emocion)
