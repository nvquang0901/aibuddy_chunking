from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple, Union

import torch


@dataclass(frozen=True)
class PrototypeBank:
    labels: List[str]          # [C]
    mat_cpu: torch.Tensor      # [C, D] on CPU (normalized or raw)


def load_prototypes(prototypes_path: Union[str, Path]) -> PrototypeBank:
    """
    Load prototypes saved as Dict[str, Tensor[D]].
    Returns:
      PrototypeBank(labels, mat_cpu)
    """
    prototypes_path = Path(prototypes_path)
    if not prototypes_path.exists():
        raise FileNotFoundError(f"prototypes not found: {prototypes_path}")

    prototypes: Dict[str, torch.Tensor] = torch.load(prototypes_path, map_location="cpu")
    if not isinstance(prototypes, dict) or not prototypes:
        raise ValueError("prototypes file must be a non-empty Dict[str, Tensor].")

    labels = list(prototypes.keys())
    mat = torch.stack([prototypes[l] for l in labels], dim=0)  # [C, D] CPU
    return PrototypeBank(labels=labels, mat_cpu=mat)
