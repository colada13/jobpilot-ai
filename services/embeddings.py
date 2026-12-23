
import os
from functools import lru_cache

import numpy as np

# Limit CPU thread usage on the local machine.
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")

MODEL_NAME = "all-MiniLM-L6-v2"
BATCH_SIZE = 8
EMBEDDING_DIM = 384


@lru_cache(maxsize=1)
def get_embedding_model():
    """
    Load the embedding model only when needed.
    Reuse the same model across requests.
    """
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(2)

    model = SentenceTransformer(
        MODEL_NAME,
        device="cpu"
    )

    return model


def generate_embeddings(texts: list[str]) -> np.ndarray:
    """
    Generate normalized semantic embeddings
    using small batches to reduce peak memory usage.
    """
    if not texts:
        return np.empty(
            (0, EMBEDDING_DIM),
            dtype=np.float32
        )

    model = get_embedding_model()

    embeddings = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False
    )

    return np.asarray(embeddings, dtype=np.float32)


def cosine_similarity(
    vector_a: np.ndarray,
    vector_b: np.ndarray
) -> float:
    """
    Calculate cosine similarity between two vectors.
    """
    norm_a = np.linalg.norm(vector_a)
    norm_b = np.linalg.norm(vector_b)

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return float(
        np.dot(vector_a, vector_b) / (norm_a * norm_b)
    )
