# services/chroma_service.py

import chromadb
import numpy as np

client = chromadb.PersistentClient(path="./cancionero_db")
collection = client.get_or_create_collection("canciones")

def guardar_cancion(cancion, audio_features, emocion):
    if not audio_features:
        return

    vector = [
        audio_features.get("valence", 0.5),
        audio_features.get("energy", 0.5)
    ]

    collection.add(
        ids=[cancion["id"]],
        documents=[f"{cancion['name']} - {cancion['artists'][0]['name']}"],
        metadatas=[{"emocion": emocion}],
        embeddings=[vector]
    )

def buscar_similares(vector_usuario):
    results = collection.query(
        query_embeddings=[vector_usuario],
        n_results=5
    )

    canciones = []
    for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
        canciones.append({"nombre": doc, "emocion": meta["emocion"]})
    return canciones
