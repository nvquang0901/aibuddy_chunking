from __future__ import annotations

from typing import List, Dict

def cosine_sim(a, b):
    # simple fallback if tensors provided; for real usage use torch
    try:
        import numpy as np
        a = np.asarray(a)
        b = np.asarray(b)
        na = a / (np.linalg.norm(a) + 1e-12)
        nb = b / (np.linalg.norm(b) + 1e-12)
        return float((na * nb).sum())
    except Exception:
        raise


def retrieve_topk(query_embedding, database_embeddings: List, top_k: int = 5):
    sims = []
    for emb in database_embeddings:
        sims.append(cosine_sim(query_embedding, emb))
    idxs = sorted(range(len(sims)), key=lambda i: sims[i], reverse=True)[:top_k]
    return [(i, sims[i]) for i in idxs]
