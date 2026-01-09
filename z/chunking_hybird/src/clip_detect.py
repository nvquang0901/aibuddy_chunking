from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Tuple, Union

import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

from utils.clip_label_embedding import PrototypeBank, load_prototypes
from utils.retrieval_label_embedding import best_label_from_prototypes


@dataclass(frozen=True)
class ImageLabelHit:
    image_path: str
    label: str
    score: float


def pad_to_square(img: Image.Image, fill=(255, 255, 255)) -> Image.Image:
    w, h = img.size
    if w == h:
        return img
    s = max(w, h)
    canvas = Image.new("RGB", (s, s), fill)
    canvas.paste(img, ((s - w) // 2, (s - h) // 2))
    return canvas


class ClipHeadingDetector:
    """
    Detect/label heading icons from images using CLIP + prototype embeddings.
    """

    def __init__(
        self,
        prototypes: PrototypeBank,
        device: Optional[str] = None,
        model_name: str = "openai/clip-vit-base-patch32",
    ):
        self.prototypes = prototypes
        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = device

        self.model = CLIPModel.from_pretrained(model_name).to(self.device).eval()
        self.processor = CLIPProcessor.from_pretrained(model_name)

    @torch.inference_mode()
    def predict_image(self, image_path: Union[str, Path]) -> Tuple[str, float]:
        p = Path(image_path)
        img = Image.open(p).convert("RGB")
        img = pad_to_square(img)

        inputs = self.processor(images=[img], return_tensors="pt")
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        feat = self.model.get_image_features(**inputs)[0].detach().cpu()  # [D] CPU

        label, score = best_label_from_prototypes(
            feat_cpu=feat,
            labels=self.prototypes.labels,
            proto_mat_cpu=self.prototypes.mat_cpu,
        )
        return label, score

    @torch.inference_mode()
    def label_images(
        self,
        image_paths: Iterable[Union[str, Path]],
        *,
        score_threshold: float = 0.9,
        skip_errors: bool = True,
    ) -> List[ImageLabelHit]:
        hits: List[ImageLabelHit] = []
        for p in image_paths:
            try:
                label, score = self.predict_image(p)
                if score >= score_threshold:
                    hits.append(ImageLabelHit(image_path=str(p), label=label, score=score))
            except Exception:
                if not skip_errors:
                    raise
        return hits


def collect_images(
    images_dir: Union[str, Path],
    *,
    exts: Tuple[str, ...] = (".png", ".jpg", ".jpeg", ".webp"),
    recursive: bool = False,
) -> List[Path]:
    images_dir = Path(images_dir)
    if not images_dir.exists():
        raise FileNotFoundError(f"images_dir not found: {images_dir}")

    it = images_dir.rglob("*") if recursive else images_dir.iterdir()
    paths = [p for p in it if p.is_file() and p.suffix.lower() in exts]
    paths.sort(key=lambda p: p.name.lower())
    return paths


def label_images_in_folder(
    images_dir: Union[str, Path],
    *,
    prototypes_path: Union[str, Path],
    score_threshold: float = 0.9,
    device: Optional[str] = None,
    recursive: bool = False,
) -> List[ImageLabelHit]:
    """
    Convenience function: folder -> hits (KHÔNG ghi txt).
    """
    image_paths = collect_images(images_dir, recursive=recursive)
    prototypes = load_prototypes(prototypes_path)
    detector = ClipHeadingDetector(prototypes=prototypes, device=device)
    return detector.label_images(image_paths, score_threshold=score_threshold)
