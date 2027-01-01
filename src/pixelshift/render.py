"""Rendering images from the matching result."""

import functools
from pathlib import Path
from typing import BinaryIO

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree  # pyright: ignore[reportAttributeAccessIssue]  # pyright: ignore[reportAttributeAccessIssue]

# Output pixels. Pixels with no point this close fall back to the KD tree.
SPLAT_RADIUS = 3.5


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


def _gap(offset: tuple[int, int]) -> float:
    """Squared distance from a pixel to the closest pixel center `offset` away.

    Args:
        offset (tuple[int, int]): The (row, column) offset, in pixels.

    Returns:
        float: The smallest squared distance between any point in the pixel and
        the center of the pixel at that offset.
    """
    return sum(max(0, abs(o) - 0.5) ** 2 for o in offset)


@functools.cache
def _splat_offsets(radius: float) -> tuple[np.ndarray, int]:
    """List the pixel offsets that a point can reach within radius, nearest first.

    Args:
        radius (float): The splat radius, in output pixels.

    Returns:
        tuple[np.ndarray, int]: [K, 2] (row, column) offsets, and the largest
        offset along one axis.
    """
    reach = int(np.ceil(radius + 0.5))
    offsets = [
        (dy, dx)
        for dy in range(-reach, reach + 1)
        for dx in range(-reach, reach + 1)
        if _gap((dy, dx)) <= radius**2
    ]
    offsets.sort(key=_gap)
    return np.array(offsets), reach


def _layers(pixel_ids: np.ndarray) -> list[np.ndarray]:
    """Split the points into groups where no two share a pixel.

    Args:
        pixel_ids (np.ndarray): [N] id of the pixel each point is in.

    Returns:
        list[np.ndarray]: The point indices of each group.
    """
    n = len(pixel_ids)
    order = np.argsort(pixel_ids, kind="stable")
    sorted_ids = pixel_ids[order]
    starts = np.flatnonzero(np.r_[True, sorted_ids[1:] != sorted_ids[:-1]])
    # rank = how many earlier points share the pixel
    rank = np.empty(n, dtype=np.intp)
    rank[order] = np.arange(n) - np.repeat(starts, np.diff(np.r_[starts, n]))
    return [np.flatnonzero(rank == k) for k in range(rank.max() + 1)]


def _nearest_points(
    points: np.ndarray, output_size: int, parallel: bool = False
) -> np.ndarray:
    """Find the nearest point to each output pixel center, exactly.

    Each point writes its distance to the pixels within SPLAT_RADIUS, and each
    pixel keeps the closest. A pixel whose closest point is within SPLAT_RADIUS is
    exact, since any closer point would have written too. The few pixels with no
    point that close use a KD tree.

    Args:
        points (np.ndarray): [N, 2] point positions, in output pixels.
        output_size (int): The width and height of the output image.
        parallel (bool): Whether to use parallel processing for the KD tree.

    Returns:
        np.ndarray: [output_size**2] index of the nearest point to each pixel.
    """
    offsets, reach = _splat_offsets(SPLAT_RADIUS)
    base = np.floor(points).astype(np.intp)
    # Position of each point relative to the center of its pixel
    frac = points - base - 0.5

    # Canvas covering the image and every point's reach (points can overshoot)
    top = min(0, base[:, 0].min()) - reach
    left = min(0, base[:, 1].min()) - reach
    height = max(output_size, base[:, 0].max() + 1) + reach - top
    width = max(output_size, base[:, 1].max() + 1) + reach - left
    pixel_ids = (base[:, 0] - top) * width + (base[:, 1] - left)
    shifts = offsets[:, 0] * width + offsets[:, 1]

    best = np.full(height * width, np.inf)
    owner = np.full(height * width, -1, dtype=np.intp)
    for layer in _layers(pixel_ids):
        layer_ids, fy, fx = pixel_ids[layer], frac[layer, 0], frac[layer, 1]
        for (dy, dx), shift in zip(offsets.tolist(), shifts.tolist(), strict=True):
            ids = layer_ids + shift
            dist2 = (dy - fy) ** 2 + (dx - fx) ** 2
            closer = dist2 < best[ids]
            best[ids[closer]] = dist2[closer]
            owner[ids[closer]] = layer[closer]

    rows = slice(-top, -top + output_size)
    cols = slice(-left, -left + output_size)
    best = best.reshape(height, width)[rows, cols].ravel()
    owner = owner.reshape(height, width)[rows, cols].ravel()

    far = best > SPLAT_RADIUS**2
    if far.any():
        pixels = np.argwhere(far.reshape(output_size, output_size)) + 0.5
        tree = cKDTree(points)
        owner[far] = tree.query(pixels, workers=-1 if parallel else 1)[1]
    return owner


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
    points = (positions + 0.5) * scale
    nearest = _nearest_points(points, output_size, parallel)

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
