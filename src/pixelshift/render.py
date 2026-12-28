"""Rendering images from the matching result."""

import numpy as np
from scipy.spatial import cKDTree  # pyright: ignore[reportAttributeAccessIssue]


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


def voronoi_frame(
    positions: np.ndarray,
    colors: np.ndarray,
    size: int,
    scale: int,
    parallel: bool = False,
) -> np.ndarray:
    """Render a frame using Voronoi tesselation.

    Args:
        positions (np.ndarray): [N, 2] positions of the source points.
        colors (np.ndarray): [N, 3] original RGB colors of the source points.
        size (int): The width and height of the image. N must be size**2.
        scale (int): The scale factor for the output image.

    Returns:
        np.ndarray: [size * scale, size * scale, 3] uint8 image.
    """
    output_size = size * scale

    pixels = np.indices((output_size, output_size), dtype=np.float32).reshape(2, -1).T
    pixels += 0.5

    points = (positions + 0.5) * scale

    tree = cKDTree(points)
    nearest = tree.query(pixels, workers=1 if parallel else -1)[1]

    frame = colors[nearest].reshape(output_size, output_size, 3)
    return frame.clip(0, 255).astype(np.uint8)
