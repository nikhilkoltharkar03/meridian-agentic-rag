"""Lightweight PCA 3D projection for visualizing real ChromaDB embeddings."""

from __future__ import annotations

import numpy as np


def project_embeddings_3d(embeddings: list[list[float]]) -> list[tuple[float, float, float]]:
    """Project high-dimensional vectors onto 3 axes normalized inside `[-1.0, 1.0]`.

    Uses centered NumPy SVD (exact PCA) so zero heavy dependencies like UMAP or
    scikit-learn are needed.

    Args:
        embeddings: List of equal-length dense float vectors.

    Returns:
        List of `(x, y, z)` coordinates aligned 1:1 with `embeddings`.
    """
    n = len(embeddings)
    if n == 0:
        return []
    if n == 1:
        return [(0.0, 0.0, 0.0)]

    matrix = np.asarray(embeddings, dtype=np.float64)
    centered = matrix - matrix.mean(axis=0, keepdims=True)
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    components = vt[: min(3, vt.shape[0])]
    projected = centered @ components.T

    # Pad to 3 columns when fewer than 3 principal components exist (e.g. 2 vectors)
    if projected.shape[1] < 3:
        pad = np.zeros((n, 3 - projected.shape[1]), dtype=np.float64)
        projected = np.hstack([projected, pad])

    max_abs = float(np.max(np.abs(projected)))
    if max_abs > 1e-12:
        projected = projected / max_abs

    return [
        (round(float(row[0]), 4), round(float(row[1]), 4), round(float(row[2]), 4))
        for row in projected
    ]
