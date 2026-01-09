from __future__ import annotations

from pathlib import Path
from typing import Tuple, List

def load_prototypes(prototypes_path: str) -> Tuple[List[str], object]:
    """Load prototypes (.pt) saved as a dict label->tensor.

    Returns (labels, mat) where mat is a stacked tensor-like object (left as loaded).
    Requires torch to operate on tensors; this helper only loads the file.
    """
    try:
        import torch
    except Exception:
        raise ImportError("torch not installed; required to load prototypes")

    p = Path(prototypes_path)
    if not p.exists():
        raise FileNotFoundError(f"Prototypes not found: {prototypes_path}")

    prototypes = torch.load(str(p))
    labels = list(prototypes.keys())
    mat = torch.stack([prototypes[l] for l in labels], dim=0)
    return labels, mat
