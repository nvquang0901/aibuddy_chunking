from __future__ import annotations

from pathlib import Path
from typing import List, Dict

def detect_headings_by_clip(prototypes_path: str, images_dir: str, top_k: int = 1) -> List[Dict]:
    """Detect headings/icons in images using CLIP prototypes.

    This function requires `transformers` and `torch`. If not available, it raises ImportError.
    It expects `prototypes_path` to be a PyTorch .pt dict mapping label->tensor.
    """
    try:
        import torch
        from transformers import CLIPProcessor, CLIPModel
        from PIL import Image
    except Exception as e:
        raise ImportError("CLIP dependencies not installed: " + str(e))

    proto = torch.load(prototypes_path)
    labels = list(proto.keys())
    mat = torch.stack([proto[l] for l in labels], dim=0)  # [C, D]

    model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").eval()
    processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")

    out = []
    images_dir = Path(images_dir)
    for p in sorted(images_dir.iterdir()):
        if not p.is_file():
            continue
        try:
            img = Image.open(p).convert("RGB")
            inputs = processor(images=[img], return_tensors="pt")
            feats = model.get_image_features(**inputs)
            feats = feats.detach()
            sims = (mat @ feats[0]).cpu()
            topk = sims.topk(min(top_k, sims.numel()))
            items = []
            for s, idx in zip(topk.values.tolist(), topk.indices.tolist()):
                items.append({"label": labels[int(idx)], "score": float(s)})
            out.append({"image": str(p), "topk": items})
        except Exception:
            continue

    return out
