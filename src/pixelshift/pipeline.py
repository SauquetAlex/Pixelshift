"""Runs the full rearrange algorithm."""

from collections.abc import Callable
from pathlib import Path

import numpy as np
from PIL import Image
from tqdm import tqdm

from pixelshift.match import match
from pixelshift.motion import endpoints, fluid_paths, straight_paths
from pixelshift.prepare import load_image, to_points
from pixelshift.render import make_palette, render_still, voronoi_frame
from pixelshift.transport import sliced_optimal_transport


def rearrange(
    source_image: str | Path | bytes,
    target_image: str | Path | bytes,
    size: int = 512,
    lam: float = 0.1,
    iterations: int = 100,
    batch_size: int = 4,
    k: int = 16,
    parallel: bool = False,
    verbose: bool = False,
    progress: Callable[[str, float], None] | None = None,
) -> dict:
    """Rearrange the source pixels to look like the target.

    Args:
        source_image (str | Path | bytes): Path to the source image, or raw bytes.
        target_image (str | Path | bytes): Path to the target image, or raw bytes.
        size (int): The width and height of the final image.
        lam (float): The weight of position against color.
        iterations (int): The number of transport iterations.
        batch_size (int): The number of directions per iteration.
        k (int): The number of nearest neighbors to consider.
        parallel (bool): Whether to use parallel processing.
        verbose (bool): Whether to print progress.
        progress (Callable[[str, float], None] | None): Function to call with updates,
            as progress(stage, fraction), where fraction goes from 0 to 1.

    Returns:
        dict: The "still" image, "taken_by" and the source "colors".
    """
    source = to_points(load_image(source_image, size=size), lam=lam)
    target = to_points(load_image(target_image, size=size), lam=lam)
    moved = sliced_optimal_transport(
        source,
        target,
        iter=iterations,
        batch_size=batch_size,
        verbose=verbose,
        parallel=parallel,
        progress=progress,
    )

    # taken_by[j] is the source pixel that lands at position j
    taken_by = match(
        moved, target, k=k, verbose=verbose, parallel=parallel, progress=progress
    )
    # Gets RGB channels only
    colors = source[:, :3]
    still = render_still(colors, taken_by, size)

    return {"still": still, "taken_by": taken_by, "colors": colors}


def animate(
    taken_by: np.ndarray,
    colors: np.ndarray,
    size: int,
    n_frames: int = 60,
    scale: int = 3,
    smooth: bool = True,
    parallel: bool = False,
    verbose: bool = False,
    fluid: bool = False,
    progress: Callable[[str, float], None] | None = None,
) -> list[Image.Image]:
    """Render the source pixels flying to their matched positions.

    Args:
        taken_by (np.ndarray): The matching from rearrange().
        colors (np.ndarray): The source colors from rearrange().
        size (int): The grid size used in rearrange().
        n_frames (int): The number of frames to render.
        scale (int): The number of output pixels per grid cell.
        smooth (bool): Whether to ease the motion in and out.
        parallel (bool): Whether to use parallel processing.
        verbose (bool): Whether to print progress.
        fluid (bool): Whether to use fluid motion.
        progress (Callable[[str, float], None] | None): Function to call with updates,
            as progress(stage, fraction), where fraction goes from 0 to 1.

    Returns:
        list[Image.Image]: The [size * scale, size * scale] palette ("P") frames,
        all sharing one palette.
    """
    start, end = endpoints(taken_by, size)
    if fluid:
        paths = fluid_paths(
            start,
            end,
            n_frames,
            substeps=2,
        )
    else:
        paths = straight_paths(start, end, n_frames, smooth)

    # Pixels only move, so every frame shares one palette
    palette_index, palette = make_palette(colors)

    frames = []
    bar = tqdm(paths, total=n_frames, desc="Rendering", disable=not verbose)
    for i, positions in enumerate(bar):
        frames.append(
            voronoi_frame(positions, palette_index, palette, size, scale, parallel)
        )
        if progress:
            progress("Rendering", (i + 1) / n_frames)
    return frames


def recolor(
    source_image: str | Path | bytes,
    target_image: str | Path | bytes,
    size: int = 512,
    iterations: int = 100,
    batch_size: int = 4,
    interpolate: float = 1.0,
    parallel: bool = False,
    verbose: bool = False,
    progress: Callable[[str, float], None] | None = None,
) -> dict:
    """Shift the source colors to match the target's, without moving pixels.

    Args:
        source_image (str | Path | bytes): The source image, as a path or raw bytes.
        target_image (str | Path | bytes): The target image, as a path or raw bytes.
        size (int): The width and height to resize both images to.
        iterations (int): The number of transport iterations.
        batch_size (int): The number of directions per iteration.
        interpolate (float): How far to shift the colors, from 0 to 1.
        parallel (bool): Whether to use parallel processing.
        verbose (bool): Whether to print progress.
        progress (Callable[[str, float], None] | None): Function to call with updates,
            as progress(stage, fraction), where fraction goes from 0 to 1.

    Returns:
        dict: The original "source" colors and the "moved" colors, both [size^2, 3].
    """
    # Gets RGB channels only
    source = to_points(load_image(source_image, size=size))[:, :3]
    target = to_points(load_image(target_image, size=size))[:, :3]
    moved = sliced_optimal_transport(
        source,
        target,
        iter=iterations,
        batch_size=batch_size,
        verbose=verbose,
        interpolate=interpolate,
        parallel=parallel,
        progress=progress,
    )

    return {"source": source, "moved": moved}


def color_shift(
    source: np.ndarray,
    moved: np.ndarray,
    size: int,
    n_frames: int = 60,
    smooth: bool = True,
    verbose: bool = False,
    progress: Callable[[str, float], None] | None = None,
) -> list[np.ndarray]:
    """Render the source colors shifting to their transported colors.

    Args:
        source (np.ndarray): [size^2, 3] original RGB colors.
        moved (np.ndarray): [size^2, 3] RGB colors after transport.
        size (int): The width and height of the image.
        n_frames (int): The number of frames to render.
        smooth (bool): Whether to ease the shift in and out.
        verbose (bool): Whether to print progress.
        progress (Callable[[str, float], None] | None): Function to call with updates,
            as progress(stage, fraction), where fraction goes from 0 to 1.

    Returns:
        list[np.ndarray]: The [size, size, 3] uint8 frames.
    """
    paths = straight_paths(source, moved, n_frames, smooth)
    frames = []
    bar = tqdm(paths, total=n_frames, desc="Rendering", disable=not verbose)
    for i, colors in enumerate(bar):
        frames.append(colors.reshape(size, size, 3).clip(0, 255).astype(np.uint8))
        if progress:
            progress("Rendering", (i + 1) / n_frames)
    return frames
