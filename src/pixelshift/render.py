"""Rendering images from the matching result."""

from pathlib import Path
from typing import BinaryIO

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree  # pyright: ignore[reportAttributeAccessIssue]  # pyright: ignore[reportAttributeAccessIssue]


def render_still(colors: np.ndarray, taken_by: np.ndarray, size: int) -> np.ndarray:
    """Build the final picture by placing each source pixel at its matched position.

    Args:
        colors (np.ndarray): [N, 3] original RGB colors of the source points.
        taken_by (np.ndarray): [N] index of the source point matched to each target
            point.
        size (int): The width and height of the image. N must be size**2.

    Returns:
        np.ndarray: [size, size, 3] uint8 image.
    """
    img = colors[taken_by].reshape(size, size, 3)
    return img.clip(0, 255).astype(np.uint8)


def make_palette(colors: np.ndarray) -> tuple[np.ndarray, list[int]]:
    """Build one 256-color GIF palette for a fixed set of colors.

    When pixels only move, every frame shows the same colors, so a single palette
    fits them all and frames need no quantizing of their own.

    Args:
        colors (np.ndarray): [N, 3] RGB colors of the source points.

    Returns:
        tuple[np.ndarray, list[int]]: [N] uint8 palette index of each source point,
        and the palette as a flat [r, g, b, r, g, b, ...] list.
    """
    img = Image.fromarray(colors.reshape(1, -1, 3).clip(0, 255).astype(np.uint8))
    quantized = img.quantize(colors=256, dither=Image.Dither.NONE)
    palette_index = np.asarray(quantized).ravel()
    palette = quantized.getpalette()
    assert palette is not None
    return palette_index, palette


def voronoi_frame(
    positions: np.ndarray,
    palette_index: np.ndarray,
    palette: list[int],
    size: int,
    scale: int,
    parallel: bool = False,
) -> Image.Image:
    """Render a frame using Voronoi tesselation.

    Args:
        positions (np.ndarray): [N, 2] positions of the source points.
        palette_index (np.ndarray): [N] palette index of each source point, from
            make_palette().
        palette (list[int]): The palette from make_palette().
        size (int): The width and height of the image. N must be size**2.
        scale (int): The scale factor for the output image.
        parallel (bool): Whether to use parallel processing.

    Returns:
        Image.Image: A [size * scale, size * scale] palette ("P") image.
    """
    output_size = size * scale

    pixels = np.indices((output_size, output_size), dtype=np.float32).reshape(2, -1).T
    pixels += 0.5

    points = (positions + 0.5) * scale

    tree = cKDTree(points)
    nearest = tree.query(pixels, workers=-1 if parallel else 1)[1]

    indices = palette_index[nearest].reshape(output_size, output_size)
    frame = Image.fromarray(indices, "P")
    frame.putpalette(palette)
    return frame


def save_gif(
    frames: list[np.ndarray] | list[Image.Image],
    output: str | Path | BinaryIO,
    duration: int = 30,
    hold: int = 15,
    boomerang: bool = False,
) -> None:
    """Write the frames to an animated GIF that loops forever.

    Args:
        frames (list[np.ndarray] | list[Image.Image]): The frames, in order, as
            uint8 RGB arrays or as images. Palette images are written as they are,
            which is much faster than quantizing RGB frames one by one.
        output (str | Path | BinaryIO): Where to save the GIF.
        duration (int): Milliseconds per frame. GIFs round this down to a multiple
            of 10.
        hold (int): Extra times to repeat the first and last frames, as a pause.
        boomerang (bool): Whether to play the frames forwards, then back.
    """
    images = [
        frame if isinstance(frame, Image.Image) else Image.fromarray(frame)
        for frame in frames
    ]
    first, last = images[0], images[-1]

    sequence = [first] * hold + images + [last] * hold
    if boomerang:
        sequence += images[-2:0:-1]

    sequence[0].save(
        output,
        format="GIF",
        save_all=True,
        append_images=sequence[1:],
        duration=duration,
        loop=0,
    )
