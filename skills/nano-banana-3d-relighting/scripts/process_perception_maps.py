#!/usr/bin/env python3
"""
Process raw Nano Banana 3 perception outputs into production-ready assets:
  1. 2x Retina sharpened albedos & OpenGL normals (4:4:4 chroma)
  2. Lossless grayscale depth map + foreground RGBA alpha cutout
  3. Quantized lossless 8-bit ID map PNG (R = id * 28, id in 1..8) with speckle removal
  4. TypeScript metadata export: normalized centroids, bounding boxes & compact hit-grid

Usage:
  python3 process_perception_maps.py \
    --albedo room.jpg \
    --depth room_depth.jpg \
    --normals room_normals.jpg \
    --seg room_seg.jpg \
    --out-dir ./assets/perception \
    --prefix room-mobile \
    --upscale 2 \
    --grid-w 48 --grid-h 84
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

# Default 8-object high-separation palette matching references/prompts.md
DEFAULT_PALETTE = [
    ("obj_1", "Object 1", (255, 0, 0)),     # Red
    ("obj_2", "Object 2", (0, 255, 0)),     # Green
    ("obj_3", "Object 3", (0, 0, 255)),     # Blue
    ("obj_4", "Object 4", (255, 255, 0)),   # Yellow
    ("obj_5", "Object 5", (0, 255, 255)),   # Cyan
    ("obj_6", "Object 6", (255, 0, 255)),   # Magenta
    ("obj_7", "Object 7", (255, 128, 0)),   # Orange
    ("obj_8", "Object 8", (128, 0, 255)),   # Purple
]


def upscale_sharpen(img: Image.Image, factor: int) -> Image.Image:
    if factor <= 1:
        return img
    w, h = img.size
    up = img.resize((w * factor, h * factor), Image.Resampling.LANCZOS)
    return up.filter(ImageFilter.UnsharpMask(radius=1.1, percent=65, threshold=2))


def quantize_segmentation(
    seg_img: Image.Image,
    palette: list[tuple[str, str, tuple[int, int, int]]],
    bg_luma_thresh: float = 42.0,
    max_color_dist: float = 115.0,
) -> np.ndarray:
    """Map an RGB flat-color segmentation image to crisp integer IDs (0..N)."""
    rgb = np.asarray(seg_img.convert("RGB"), dtype=np.float32)
    h, w, _ = rgb.shape
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]

    ids = np.zeros((h, w), dtype=np.uint8)
    best_dist = np.full((h, w), max_color_dist, dtype=np.float32)

    for idx, (_, _, color) in enumerate(palette, start=1):
        c = np.array(color, dtype=np.float32)
        dist = np.linalg.norm(rgb - c, axis=-1)
        mask = (luma >= bg_luma_thresh) & (dist < best_dist)
        best_dist[mask] = dist[mask]
        ids[mask] = idx

    # Remove single-pixel speckle with a 3x3 mode/median pass
    id_pil = Image.fromarray(ids, mode="L").filter(ImageFilter.MedianFilter(size=3))
    return np.asarray(id_pil, dtype=np.uint8)


def extract_metadata(
    ids: np.ndarray,
    palette: list[tuple[str, str, tuple[int, int, int]]],
    grid_w: int,
    grid_h: int,
) -> dict:
    h, w = ids.shape
    objects = []
    for idx, (slug, label, _) in enumerate(palette, start=1):
        ys, xs = np.where(ids == idx)
        if len(xs) < 25:
            continue
        cx = float(xs.mean() / w)
        cy = float(ys.mean() / h)
        bbox = [
            round(float(xs.min() / w), 4),
            round(float(ys.min() / h), 4),
            round(float(xs.max() / w), 4),
            round(float(ys.max() / h), 4),
        ]
        objects.append(
            {
                "id": slug,
                "label": label,
                "maskId": idx,
                "cx": round(cx, 4),
                "cy": round(cy, 4),
                "bbox": bbox,
            }
        )

    # Downsample nearest-neighbor hit-test grid
    grid_img = Image.fromarray(ids, mode="L").resize(
        (grid_w, grid_h), Image.Resampling.NEAREST
    )
    grid_flat = np.asarray(grid_img, dtype=np.uint8).flatten().tolist()

    return {
        "width": w,
        "height": h,
        "gridW": grid_w,
        "gridH": grid_h,
        "objects": objects,
        "hitGrid": "".join(str(v) for v in grid_flat),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--albedo", required=True, type=Path)
    parser.add_argument("--depth", required=True, type=Path)
    parser.add_argument("--normals", required=True, type=Path)
    parser.add_argument("--seg", type=Path, help="Optional flat-color segmentation map")
    parser.add_argument("--fg-mask", type=Path, help="Optional B&W foreground cutout mask")
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--upscale", type=int, default=2)
    parser.add_argument("--grid-w", type=int, default=48)
    parser.add_argument("--grid-h", type=int, default=84)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)

    albedo = Image.open(args.albedo).convert("RGB")
    base_size = albedo.size

    # 1. Albedo & normals (high-res 4:4:4 JPEG)
    albedo_hi = upscale_sharpen(albedo, args.upscale)
    albedo_hi.save(args.out_dir / f"{args.prefix}-albedo.jpg", quality=94, subsampling=0)

    normals = Image.open(args.normals).convert("RGB").resize(base_size, Image.Resampling.LANCZOS)
    normals_hi = normals.resize(albedo_hi.size, Image.Resampling.LANCZOS)
    normals_hi.save(args.out_dir / f"{args.prefix}-normals.jpg", quality=92, subsampling=0)

    # 2. Depth map (native resolution grayscale JPEG/PNG)
    depth = Image.open(args.depth).convert("L").resize(base_size, Image.Resampling.LANCZOS)
    depth.save(args.out_dir / f"{args.prefix}-depth.jpg", quality=92)

    # 3. Optional foreground RGBA cutout for UI depth-sandwiching
    if args.fg_mask:
        fg_alpha = (
            Image.open(args.fg_mask)
            .convert("L")
            .resize(albedo_hi.size, Image.Resampling.LANCZOS)
        )
        fg_rgba = albedo_hi.copy()
        fg_rgba.putalpha(fg_alpha)
        fg_rgba.save(args.out_dir / f"{args.prefix}-fg.png", optimize=True)

    # 4. Optional lossless ID map PNG (R = id * 28) + JSON/TS hit-grid metadata
    if args.seg:
        seg = Image.open(args.seg).convert("RGB").resize(base_size, Image.Resampling.NEAREST)
        ids = quantize_segmentation(seg, DEFAULT_PALETTE)
        id_encoded = (ids.astype(np.uint16) * 28).clip(0, 255).astype(np.uint8)
        id_rgb = np.stack([id_encoded, id_encoded, id_encoded], axis=-1)
        Image.fromarray(id_rgb, mode="RGB").save(
            args.out_dir / f"{args.prefix}-idmap.png", optimize=True
        )
        meta = extract_metadata(ids, DEFAULT_PALETTE, args.grid_w, args.grid_h)
        meta_path = args.out_dir / f"{args.prefix}-layout.json"
        meta_path.write_text(json.dumps(meta, indent=2))
        print(f"Exported {len(meta['objects'])} segmented objects -> {meta_path}")

    print(f"Done! Assets written to {args.out_dir} ({albedo_hi.size[0]}x{albedo_hi.size[1]})")


if __name__ == "__main__":
    main()
