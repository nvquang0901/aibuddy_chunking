from __future__ import annotations

from typing import List, Tuple

import torch
import torch.nn.functional as F


def normalize_rows(x: torch.Tensor) -> torch.Tensor:
    """
    Normalize last dim.
    - If x is [D], returns [D]
    - If x is [C, D], returns [C, D]
    """
    return F.normalize(x, dim=-1)


def best_label_from_prototypes(
    feat_cpu: torch.Tensor,          # [D] CPU
    labels: List[str],
    proto_mat_cpu: torch.Tensor,     # [C, D] CPU
) -> Tuple[str, float]:
    """
    Compute cosine similarity via dot product after L2 normalize.
    Returns best (label, score).
    """
    if feat_cpu.dim() != 1:
        raise ValueError("feat_cpu must be 1D [D].")

    feat = normalize_rows(feat_cpu)  # [D]
    proto = normalize_rows(proto_mat_cpu)  # [C, D]

    sims = proto @ feat  # [C]
    best_idx = int(torch.argmax(sims).item())
    best_score = float(sims[best_idx].item())
    return labels[best_idx], best_score
