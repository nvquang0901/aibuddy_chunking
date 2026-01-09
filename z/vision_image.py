import numpy as np
import torch
import torchvision.transforms as T
# from decord import VideoReader, cpu
from PIL import Image
from torchvision.transforms.functional import InterpolationMode
from transformers import AutoModel, AutoTokenizer

IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)

def build_transform(input_size):
    MEAN, STD = IMAGENET_MEAN, IMAGENET_STD
    transform = T.Compose([
        T.Lambda(lambda img: img.convert('RGB') if img.mode != 'RGB' else img),
        T.Resize((input_size, input_size), interpolation=InterpolationMode.BICUBIC),
        T.ToTensor(),
        T.Normalize(mean=MEAN, std=STD)
    ])
    return transform

def find_closest_aspect_ratio(aspect_ratio, target_ratios, width, height, image_size):
    best_ratio_diff = float('inf')
    best_ratio = (1, 1)
    area = width * height
    for ratio in target_ratios:
        target_aspect_ratio = ratio[0] / ratio[1]
        ratio_diff = abs(aspect_ratio - target_aspect_ratio)
        if ratio_diff < best_ratio_diff:
            best_ratio_diff = ratio_diff
            best_ratio = ratio
        elif ratio_diff == best_ratio_diff:
            if area > 0.5 * image_size * image_size * ratio[0] * ratio[1]:
                best_ratio = ratio
    return best_ratio

def dynamic_preprocess(image, min_num=1, max_num=12, image_size=448, use_thumbnail=False):
    orig_width, orig_height = image.size
    aspect_ratio = orig_width / orig_height

    # calculate the existing image aspect ratio
    target_ratios = set(
        (i, j) for n in range(min_num, max_num + 1) for i in range(1, n + 1) for j in range(1, n + 1) if
        i * j <= max_num and i * j >= min_num)
    target_ratios = sorted(target_ratios, key=lambda x: x[0] * x[1])

    # find the closest aspect ratio to the target
    target_aspect_ratio = find_closest_aspect_ratio(
        aspect_ratio, target_ratios, orig_width, orig_height, image_size)

    # calculate the target width and height
    target_width = image_size * target_aspect_ratio[0]
    target_height = image_size * target_aspect_ratio[1]
    blocks = target_aspect_ratio[0] * target_aspect_ratio[1]

    # resize the image
    resized_img = image.resize((target_width, target_height))
    processed_images = []
    for i in range(blocks):
        box = (
            (i % (target_width // image_size)) * image_size,
            (i // (target_width // image_size)) * image_size,
            ((i % (target_width // image_size)) + 1) * image_size,
            ((i // (target_width // image_size)) + 1) * image_size
        )
        # split the image
        split_img = resized_img.crop(box)
        processed_images.append(split_img)
    assert len(processed_images) == blocks
    if use_thumbnail and len(processed_images) != 1:
        thumbnail_img = image.resize((image_size, image_size))
        processed_images.append(thumbnail_img)
    return processed_images

def load_image(image_file, input_size=448, max_num=12):
    image = Image.open(image_file).convert('RGB')
    transform = build_transform(input_size=input_size)
    images = dynamic_preprocess(image, image_size=input_size, use_thumbnail=True, max_num=max_num)
    pixel_values = [transform(image) for image in images]
    pixel_values = torch.stack(pixel_values)
    return pixel_values

model = AutoModel.from_pretrained(
    "5CD-AI/Vintern-1B-v3_5",
    torch_dtype=torch.bfloat16,
    low_cpu_mem_usage=True,
    trust_remote_code=True,
    use_flash_attn=False,
).eval().cuda()

tokenizer = AutoTokenizer.from_pretrained("5CD-AI/Vintern-1B-v3_5", trust_remote_code=True, use_fast=False)

# test_image = 'scratch\lesson1-picture-4.png'

# pixel_values = load_image(test_image, max_num=6).to(torch.bfloat16).cuda()
# generation_config = dict(max_new_tokens= 1024, do_sample=False, num_beams = 3, repetition_penalty=2.5)

# question = '<image>\nTrích xuất thông tin chính trong ảnh và trả về dạng markdown.'

# response, history = model.chat(tokenizer, pixel_values, question, generation_config, history=None, return_history=True)
# print(f'User: {question}\nAssistant: {response}')

#question = "Câu hỏi khác ......"
#response, history = model.chat(tokenizer, pixel_values, question, generation_config, history=history, return_history=True)
#print(f'User: {question}\nAssistant: {response}')
import os
import torch

@torch.inference_mode()
def describe_image_for_chunk(
    image_path: str,
    model,
    tokenizer,
    input_size: int = 448,
    max_num: int = 6,
    max_new_tokens: int = 256,
    num_beams: int = 3,
) -> str:
    if not os.path.exists(image_path):
        return f"(Không tìm thấy ảnh tại: {image_path})"

    pixel_values = load_image(image_path, input_size=input_size, max_num=max_num)
    pixel_values = pixel_values.to(torch.bfloat16).cuda()

    generation_config = dict(
        max_new_tokens=max_new_tokens,
        do_sample=False,
        num_beams=num_beams,
        repetition_penalty=2.5,
    )

    prompt = (
        "<image>\n"
        "Mô tả bức ảnh bằng tiếng Việt, ngắn gọn (2–5 câu).\n"
        "Nếu có chữ trong ảnh, trích lại nội dung chữ (nếu đọc được).\n"
        "Không dùng bullet, không markdown."
    )

    resp, _ = model.chat(
        tokenizer, pixel_values, prompt, generation_config,
        history=None, return_history=True
    )
    return resp.strip()

import re
from typing import Optional, List, Tuple

HEADING_RE = re.compile(r'^(#{1,6})\s+(.*)\s*$')

def find_last_heading(lines: List[str], idx: int) -> Optional[str]:
    """Tìm heading gần nhất phía trên dòng idx."""
    for j in range(idx, -1, -1):
        m = HEADING_RE.match(lines[j].strip())
        if m:
            return m.group(2).strip()
    return None
import json

IMAGE_MD_PATTERN = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')

def build_image_index_and_rewrite_md(
    md_text: str,
    md_path: str,
    model,
    tokenizer,
) -> tuple[str, list[dict]]:
    """
    Returns:
      - rewritten_md: markdown đã thay ![]() bằng 'Ảnh i'
      - image_chunks: list các dict chunk ảnh (mô tả + metadata)
    """
    base_dir = os.path.dirname(md_path)

    def resolve_path(p: str) -> str:
        p = p.strip().strip('"').strip("'")
        p = p.replace("\\", os.sep).replace("/", os.sep)
        if not os.path.isabs(p):
            p = os.path.join(base_dir, p)
        return os.path.normpath(p)

    lines = md_text.splitlines()
    rewritten_lines = []
    image_chunks = []
    img_counter = 0

    for i, line in enumerate(lines):
        m = IMAGE_MD_PATTERN.search(line)
        if not m:
            rewritten_lines.append(line)
            continue

        # hỗ trợ trường hợp 1 dòng chứa nhiều image tag (hiếm nhưng xử lý luôn)
        def repl(match: re.Match) -> str:
            nonlocal img_counter
            img_counter += 1
            rel_path = match.group(1)
            abs_path = resolve_path(rel_path)

            heading = find_last_heading(lines, i)
            description = describe_image_for_chunk(abs_path, model, tokenizer)

            image_chunks.append({
                "image_id": img_counter,
                "ref": f"Ảnh {img_counter}",
                "source_md": os.path.normpath(md_path),
                "line_number": i + 1,           # 1-based cho dễ debug
                "section_heading": heading,     # có thể None
                "image_path_rel": rel_path,
                "image_path_abs": abs_path,
                "description": description,
            })
            return f"Ảnh {img_counter}"

        new_line = IMAGE_MD_PATTERN.sub(repl, line)
        rewritten_lines.append(new_line)

    rewritten_md = "\n".join(rewritten_lines)
    return rewritten_md, image_chunks
def write_jsonl(path: str, items: list[dict]):
    with open(path, "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
def write_image_chunks_md(path: str, items: list[dict]):
    with open(path, "w", encoding="utf-8") as f:
        for it in items:
            f.write(f"## {it['ref']}\n\n")
            f.write(f"- source_md: `{it['source_md']}`\n")
            f.write(f"- line_number: {it['line_number']}\n")
            if it["section_heading"]:
                f.write(f"- section_heading: {it['section_heading']}\n")
            f.write(f"- image_path: `{it['image_path_rel']}`\n\n")
            f.write(f"{it['description']}\n\n---\n\n")
def process_md_to_image_refs_and_chunks(
    md_path: str,
    model,
    tokenizer,
    out_md_path: str | None = None,
    out_images_jsonl: str | None = None,
    out_images_md: str | None = None,
):
    assert os.path.exists(md_path), f"File not found: {md_path}"

    with open(md_path, "r", encoding="utf-8") as f:
        md_text = f.read()

    rewritten_md, image_chunks = build_image_index_and_rewrite_md(
        md_text=md_text,
        md_path=md_path,
        model=model,
        tokenizer=tokenizer,
    )

    base, ext = os.path.splitext(md_path)
    if out_md_path is None:
        out_md_path = base + ".with-image-refs" + ext
    if out_images_jsonl is None:
        out_images_jsonl = base + ".images.jsonl"
    if out_images_md is None:
        out_images_md = base + ".images.md"

    with open(out_md_path, "w", encoding="utf-8") as f:
        f.write(rewritten_md)

    write_jsonl(out_images_jsonl, image_chunks)
    write_image_chunks_md(out_images_md, image_chunks)

    print(f"✅ Rewritten MD: {out_md_path}")
    print(f"✅ Image chunks JSONL: {out_images_jsonl}")
    print(f"✅ Image chunks MD: {out_images_md}")

    return out_md_path, out_images_jsonl, out_images_md
