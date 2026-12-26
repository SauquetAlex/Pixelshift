"""Runs the full rearrange algorithm."""

from pathlib import Path

from pixelshift.match import match
from pixelshift.prepare import load_image, to_points
from pixelshift.render import render_still
from pixelshift.transport import sliced_optimal_transport


def rearrange(
    source_image: str | Path,
    target_image: str | Path,
    size: int = 512,
    lam: float = 0.1,
    iterations: int = 100,
    batch_size: int = 4,
    k: int = 16,
    parallel: bool = True,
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
        verbose=True,
        parallel=parallel,
    )

    # taken_by[j] is the source pixel that lands at position j
    taken_by = match(moved, target, k=k, verbose=True, parallel=parallel)
    # Gets RGB channels only
    colors = source[:, :3]
    still = render_still(colors, taken_by, size)

    return {"still": still, "taken_by": taken_by, "colors": colors}
