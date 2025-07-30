# services/emotion_service.py

import numpy as np

def etiquetar_emocion(audio):
    if not audio:
        return "desconocido"

    valence = audio.get("valence", 0.5)
    energy = audio.get("energy", 0.5)

    if valence > 0.6 and energy > 0.6:
        return "felicidad"
    elif valence < 0.4 and energy < 0.4:
        return "tristeza"
    elif energy > 0.7 and valence < 0.5:
        return "ira"
    else:
        return "calma"

def vector_por_emocion(emocion):
    vectores = {
        "felicidad": [0.9, 0.8],
        "tristeza": [0.2, 0.3],
        "ira": [0.3, 0.9],
        "calma": [0.6, 0.4]
    }
    return np.array(vectores.get(emocion, [0.5, 0.5]))
