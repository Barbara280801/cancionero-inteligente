# controllers/routes.py
import json
from flask import Blueprint, redirect, render_template, request

from services.spotify_service import (
    get_token,
    search_tracks,
    get_audio_features,
    get_genres
)


main = Blueprint('main', __name__)

@main.route('/')
def index():
    return redirect('/seleccionar')

@main.route('/seleccionar')
def seleccionar():
    token = get_token()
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
        cancion['emocion'] = emocion
        cancion['spotify_url'] = f"https://open.spotify.com/track/{cancion['id']}"
        canciones.append(cancion)

    return render_template("buscar.html", canciones=canciones, genero=genero, emocion=emocion)
