"""Runs the full rearrange algorithm."""

from pathlib import Path

import numpy as np
from tqdm import tqdm

from pixelshift.match import match
from pixelshift.motion import endpoints, fluid_paths, straight_paths
from pixelshift.prepare import load_image, to_points
from pixelshift.render import render_still, voronoi_frame
from pixelshift.transport import sliced_optimal_transport


def rearrange(
    source_image: str | Path,
    target_image: str | Path,
    size: int = 512,
    lam: float = 0.1,
    iterations: int = 100,
    batch_size: int = 4,
    k: int = 16,
    parallel: bool = False,
    verbose: bool = False,
) -> dict:
    """Rearrange the source pixels to look like the target.

    Args:
        source_image (str | Path): Path to the source image.
        target_image (str | Path): Path to the target image.
        size (int): The width and height of the final image.
        lam (float): The weight of position against color.
        iterations (int): The number of transport iterations.
        batch_size (int): The number of directions per iteration.
        k (int): The number of nearest neighbors to consider.
        parallel (bool): Whether to use parallel processing.
        verbose (bool): Whether to print progress.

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
    )

    # taken_by[j] is the source pixel that lands at position j
    taken_by = match(moved, target, k=k, verbose=verbose, parallel=parallel)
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
) -> list[np.ndarray]:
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

    Returns:
        list[np.ndarray]: The [size * scale, size * scale, 3] uint8 frames.
    """
    start, end = endpoints(taken_by, size)
    if fluid:
        paths = fluid_paths(
            start,
            end,
            n_frames,
            substeps=4,
        )
    else:
        paths = straight_paths(start, end, n_frames, smooth)
    return [
        voronoi_frame(positions, colors, size, scale, parallel)
        for positions in tqdm(
            paths, total=n_frames, desc="Rendering", disable=not verbose
        )
    ]


def color_shift(
    source: np.ndarray,
    moved: np.ndarray,
    size: int,
    n_frames: int = 60,
    smooth: bool = True,
    verbose: bool = False,
) -> list[np.ndarray]:
    """Render the source colors shifting to their transported colors.

    Args:
        source (np.ndarray): [size^2, 3] original RGB colors.
        moved (np.ndarray): [size^2, 3] RGB colors after transport.
        size (int): The width and height of the image.
        n_frames (int): The number of frames to render.
        smooth (bool): Whether to ease the shift in and out.
        verbose (bool): Whether to print progress.

    Returns:
        list[np.ndarray]: The [size, size, 3] uint8 frames.
    """
    paths = straight_paths(source, moved, n_frames, smooth)
    return [
        colors.reshape(size, size, 3).clip(0, 255).astype(np.uint8)
        for colors in tqdm(paths, total=n_frames, desc="Rendering", disable=not verbose)
    ]
