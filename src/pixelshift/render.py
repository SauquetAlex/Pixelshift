"""Rendering images from the matching result."""

import numpy as np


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
