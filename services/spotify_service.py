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
# Los términos se eligieron midiendo la popularidad de las canciones que
# devuelve cada uno, sobre 50 resultados en los géneros pop y rock. Se
# descartaron los que traían canciones desconocidas: "melancolía" (mediana de
# popularidad 15), "intense" (7), "chillout" (10) y "suave" (20). Los términos
# en inglés rinden mejor porque el catálogo los indexa con más frecuencia.
TERMINOS_EMOCION = {
    "felicidad": ["happy", "party", "feel good"],
    "tristeza": ["slow", "sad", "lonely"],
    "ira": ["hard", "power", "heavy"],
    "relajación": ["acoustic", "smooth", "relax"],
}

# Fuente principal de la emoción: listas de reproducción ajenas.
#
# Spotify no expone ya ningún indicador acústico, de modo que no hay forma de
# saber si una canción "suena" furiosa. Sí es posible, en cambio, aprovechar el
# trabajo de quienes agrupan canciones por estado de ánimo: una lista titulada
# "de la rabia al poder" contiene canciones furiosas aunque ninguna lleve esa
# palabra en el título. La emoción proviene así de una valoración humana y no
# de una coincidencia de texto.
#
# Se consultan términos en español y en inglés porque las listas están escritas
# en ambos idiomas y los géneros latinos aparecen sobre todo en las primeras.
TERMINOS_LISTA = {
    "felicidad": ["feliz", "happy", "fiesta", "good vibes"],
    "tristeza": ["triste", "sad songs", "desamor", "melancolia"],
    "ira": ["rabia", "angry", "furia", "rage"],
    "relajación": ["relax", "chill", "tranquilo", "calma"],
}

LISTAS_POR_CONSULTA = 3    # listas que se agregan por búsqueda
CANCIONES_POR_LISTA = 50   # canciones que se leen de cada lista

# De cada consulta se recuperan 50 candidatos y se ofrecen los más conocidos.
# Pedir 50 cuesta lo mismo que pedir 10: una sola llamada.
CANDIDATOS_POR_CONSULTA = 50
CABEZA_POPULARIDAD = 25  # de entre los 25 más populares se sortea la muestra


def _buscar(sp, consulta):
    """Devuelve el conjunto de candidatos de una consulta (hasta 50 canciones)."""
    if Config.MODO_DESARROLLO:
        cache = _cache_leer()
        pozo = cache.get(consulta)
        if pozo is not None:
            return pozo

    total = _llamar(sp, consulta, limit=1)['tracks']['total']
    if total == 0:
        if Config.MODO_DESARROLLO:
            cache = _cache_leer()
            cache[consulta] = []
            _cache_escribir(cache)
        return []

    # Spotify tope los resultados de una búsqueda por género (~100), así que el
    # desplazamiento se sortea dentro del rango real. Con uno aleatorio fijo la
    # búsqueda volvía vacía casi siempre.
    offset = random.randint(0, max(0, total - CANDIDATOS_POR_CONSULTA))
    res = _llamar(sp, consulta, limit=CANDIDATOS_POR_CONSULTA, offset=offset)
    items = res.get('tracks', {}).get('items', [])

    if Config.MODO_DESARROLLO:
        cache = _cache_leer()
        cache[consulta] = items
        _cache_escribir(cache)

    return items


def _candidatos_desde_listas(sp, genero, emocion):
    """Reúne canciones de listas ajenas dedicadas a esa emoción y ese género."""
    terminos = list(TERMINOS_LISTA.get(emocion, []))
    if not terminos:
        return []
    random.shuffle(terminos)

    for termino in terminos:
        consulta = f'{termino} {genero}'
        clave = f'LISTAS::{consulta}'

        if Config.MODO_DESARROLLO:
            guardadas = _cache_leer().get(clave)
            if guardadas is not None:
                if guardadas:
                    return guardadas
                continue

        canciones = _recopilar_de_listas(sp, consulta)

        if Config.MODO_DESARROLLO:
            cache = _cache_leer()
            cache[clave] = canciones
            _cache_escribir(cache)

        if canciones:
            return canciones

    return []


def _recopilar_de_listas(sp, consulta):
    try:
        res = sp.search(q=consulta, type='playlist', limit=LISTAS_POR_CONSULTA)
    except SpotifyException:
        return []
    except requests.RequestException as e:
        raise ServicioNoDisponible("No se pudo contactar con el servicio de música.") from e

    # La API intercala entradas nulas entre las listas devueltas.
    listas = [p for p in res.get('playlists', {}).get('items', []) or [] if p]

    canciones, vistos = [], set()
    for lista in listas:
        try:
            items = sp.playlist_items(
                lista['id'], limit=CANCIONES_POR_LISTA,
                fields='items(track(id,name,popularity,preview_url,artists(name),album(images)))',
            )
        except SpotifyException:
            continue

        for entrada in items.get('items', []) or []:
            track = entrada.get('track') if entrada else None
            # Los episodios de pódcast y las canciones retiradas llegan sin id.
            if not track or not track.get('id') or track['id'] in vistos:
                continue
            vistos.add(track['id'])
            canciones.append(track)

    return canciones


def _mediana_popularidad(candidatos):
    if not candidatos:
        return 0
    pops = sorted(t.get('popularity', 0) for t in candidatos)
    return pops[len(pops) // 2]


def _pozo_pobre(candidatos):
    """Un conjunto es pobre si trae pocas canciones o solo canciones ignotas."""
    return len(candidatos) < 20 or _mediana_popularidad(candidatos) < 15


def _candidatos_para(sp, genero, termino):
    """Obtiene candidatos combinando las dos formas de consultar el catálogo.

    El filtro `genre:` da buenos resultados en los géneros anglosajones, pero
    en los latinos apenas está poblado: `genre:salsa happy` devuelve una sola
    canción con popularidad 0, mientras que `salsa happy` devuelve cincuenta
    con éxitos conocidos entre ellas. Se prueba primero el filtro y solo se
    recurre al texto plano cuando el resultado es pobre, de modo que la
    llamada adicional se hace únicamente donde hace falta.
    """
    conjunto = _buscar(sp, f'genre:{genero} {termino}')
    if not _pozo_pobre(conjunto):
        return conjunto

    alternativo = _buscar(sp, f'{genero} {termino}')
    if _mediana_popularidad(alternativo) > _mediana_popularidad(conjunto):
        return alternativo
    return conjunto or alternativo


def _mas_conocidas(candidatos, limit):
    """Muestra aleatoria de entre las canciones más populares del conjunto.

    Ordenar por popularidad y devolver siempre las mismas incumpliría RF-11, y
    sortear sobre el conjunto entero devuelve canciones desconocidas. Se sortea
    por tanto dentro de la cabeza del ranking.
    """
    if not candidatos:
        return []
    ordenadas = sorted(candidatos, key=lambda t: t.get('popularity', 0), reverse=True)
    cabeza = ordenadas[:max(CABEZA_POPULARIDAD, limit)]
    return random.sample(cabeza, min(limit, len(cabeza)))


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

    # 1. Listas de reproducción: la emoción la aporta quien las armó.
    candidatos = _candidatos_desde_listas(sp, genero, emocion)

    # 2. Si no hay listas útiles, se recurre a la búsqueda por texto.
    if _pozo_pobre(candidatos):
        for termino in terminos:
            alternativos = _candidatos_para(sp, genero, termino)
            if not _pozo_pobre(alternativos):
                candidatos = alternativos
                break
            candidatos = candidatos or alternativos

    # 3. Último recurso, para no devolver una pantalla vacía.
    if not candidatos:
        candidatos = _buscar(sp, base) or _buscar(sp, genero)

    canciones = []
    for track in _mas_conocidas(candidatos, limit):
        canciones.append({
            'nombre': track['name'],
            'artista': track['artists'][0]['name'] if track['artists'] else 'Desconocido',
            # Spotify dejó de exponer preview_url en las apps nuevas: puede
            # no venir en la respuesta, así que nunca se accede directo.
            'preview': track.get('preview_url'),
            'imagen': track['album']['images'][0]['url'] if track['album']['images'] else '',
            'popularidad': track.get('popularity', 0),
            'id': track['id']
        })

    return canciones

def get_audio_features(track_id, token):
    url = f"https://api.spotify.com/v1/audio-features/{track_id}"
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(url, headers=headers)
    return r.json() if r.status_code == 200 else {}
