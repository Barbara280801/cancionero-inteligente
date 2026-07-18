# controllers/routes.py
from flask import Blueprint, redirect, render_template, request

from services.spotify_service import (
    ServicioNoDisponible,
    get_token,
    search_tracks,
    get_genres
)


main = Blueprint('main', __name__)


@main.route('/')
def index():
    return redirect('/seleccionar')


@main.route('/seleccionar')
def seleccionar():
    # El catálogo de géneros es una lista fija, así que esta pantalla no
    # necesita token ni consulta al proveedor: pedirlo aquí hacía que la
    # página de inicio devolviera error 500 cuando el proveedor fallaba.
    # canciones=None distingue "aún no se ha buscado" de "se buscó y no hubo
    # resultados", que en la plantilla se muestran de forma distinta.
    return render_template(
        'seleccionar.html',
        generos=get_genres(None),
        canciones=None,
    )


@main.route('/buscar', methods=['POST'])
def buscar():
    genero = request.form.get('genero')
    emocion = request.form.get('emocion')

    # Un fallo del proveedor externo se muestra como aviso en la pantalla de
    # resultados: antes dejaba la petición sin respuesta (defecto DEF-011).
    try:
        token = get_token()
        canciones = search_tracks(genero, token, emocion=emocion)
    except ServicioNoDisponible as e:
        return render_template(
            'seleccionar.html',
            generos=get_genres(None),
            canciones=[],
            genero_sel=genero,
            emocion_sel=emocion,
            error=str(e),
        )

    for cancion in canciones:
        cancion['emocion'] = emocion
        cancion['spotify_url'] = f"https://open.spotify.com/track/{cancion['id']}"

    # Se reutiliza la misma plantilla: el formulario queda arriba con la
    # selección conservada y los resultados aparecen debajo, sin saltar de página.
    return render_template(
        'seleccionar.html',
        generos=get_genres(token),
        canciones=canciones,
        genero_sel=genero,
        emocion_sel=emocion,
    )
