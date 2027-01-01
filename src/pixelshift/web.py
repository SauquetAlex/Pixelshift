"""Entry point for the website: image bytes in, GIF bytes out."""

import io
from collections.abc import Callable

import numpy as np
from PIL import Image
from tqdm import tqdm

from pixelshift.pipeline import animate, color_shift, rearrange, recolor
from pixelshift.render import save_gif

tqdm.monitor_interval = 0  # Removing background thread


def _to_png(img: np.ndarray) -> bytes:
    """Convert an RGB image to PNG bytes."""
    buffer = io.BytesIO()
    Image.fromarray(img.clip(0, 255).astype(np.uint8)).save(buffer, format="PNG")
    return buffer.getvalue()


def run(
    source_bytes: bytes,
    target_bytes: bytes,
    mode: str = "rearrange",
    size: int = 128,
    n_frames: int = 60,
    lam: float = 0.5,
    fluid: bool = True,
    scale: int = 3,
    interpolate: float = 1.0,
    boomerang: bool = True,
    animated: bool = True,
    progress: Callable[[str, float], None] | None = None,
) -> bytes:
    """Turn two images into a GIF, or into a single final image.

    Args:
        source_bytes (bytes): The source image file.
        target_bytes (bytes): The target image file.
        mode (str): "rearrange" to move the pixels, "recolor" to shift the colors.
        size (int): The width and height to resize both images to.
        n_frames (int): The number of frames in the GIF.
        lam (float): The weight of position against color (rearrange only).
        fluid (bool): Whether the pixels push each other as they move (rearrange
            only).
        scale (int): The number of GIF pixels per grid cell (rearrange only).
        interpolate (float): How far to shift the colors, from 0 (old colors) to 1
            (new colors) (recolor only).
        boomerang (bool): Whether the GIF plays forwards, then back.
        animated (bool): Whether to return a GIF rather than only the final image.
        progress (Callable[[str, float], None] | None): A callback function to track
            progress.

    Returns:
        bytes: The GIF file, or a PNG if animated is False.

    Raises:
        ValueError: If the mode is unknown.
    """
    if mode == "rearrange":
        result = rearrange(
            source_bytes, target_bytes, size=size, lam=lam, progress=progress
        )
        if not animated:
            return _to_png(result["still"])
        frames = animate(
            result["taken_by"],
            result["colors"],
            size,
            n_frames,
            scale=scale,
            fluid=fluid,
            progress=progress,
        )
    elif mode == "recolor":
        result = recolor(
            source_bytes,
            target_bytes,
            size=size,
            interpolate=interpolate,
            progress=progress,
        )
        if not animated:
            return _to_png(result["moved"].reshape(size, size, 3))
        frames = color_shift(
            result["source"], result["moved"], size, n_frames, progress=progress
        )
    else:
        raise ValueError(f"unknown mode: {mode}")

    if progress:
        progress("Saving", 0.0)

    buffer = io.BytesIO()
    save_gif(frames, buffer, boomerang=boomerang)

    if progress:
        progress("Saving", 1.0)
    return buffer.getvalue()
