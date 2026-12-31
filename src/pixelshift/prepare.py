"""Preparing images for the OT algorithms."""

import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


def load_image(source: str | Path | bytes, size: int) -> np.ndarray:
    """Load an image as an [N, N, 3] grid of RGB floats in [0, 255].

    The image is EXIF-rotated, converted to RGB, then center-cropped and
    resized to (size x size).

    Args:
        source (str | Path | bytes): Path to the image file or bytes.
        size (int): Desired size of the image (width, height).

    Returns:
        np.ndarray: RGB values of the image grid.

    Raises:
        ValueError: If size is not positive.
    """
    if size <= 0:
        raise ValueError("size must be a positive integer")

    img = Image.open(io.BytesIO(source) if isinstance(source, bytes) else source)
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGB")
    img = ImageOps.fit(img, (size, size))

    return np.asarray(img).astype(np.float32)


def to_points(img: np.ndarray, lam: float = 0.0) -> np.ndarray:
    """Convert image to points for the SOT algorithms.

    Args:
        img (np.ndarray): [N, N, 3] grid of RGB values [0, 255]
        lam (float): Lambda parameter to weight distance against color. Larger values
            give more weight to position. Should be between 0 and 1.

    Returns:
        np.ndarray: [N^2, 5] one row per pixel in row major order. The columns contain
            R, G, B, lam * row, lam * col, with row and col scaled to [0, 255].

    Raises:
        ValueError: If the image is not RGB or not square. Or if lam is negative.
    """
    if img.ndim != 3 or img.shape[2] != 3:
        raise ValueError("image must be RGB")

    if img.shape[0] != img.shape[1]:
        raise ValueError("image must be square")

    if lam < 0.0:
        raise ValueError("lam must be non-negative")

    n = img.shape[0]

    colors = img.reshape((-1, 3))  # Flattens: RGB for each pixel. [N^2, 3]
    positions = (
        np.indices((n, n), dtype=np.float32).reshape((2, -1)).T
    )  # for each pixel, (row, col)
    if n > 1:
        positions *= (255 / (n - 1)) * lam

    return np.hstack((colors, positions))
