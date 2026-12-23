import numpy as np
from PIL import Image

from pixelshift.prepare import load_image, to_points

N = 16


def make_points(tmp_path, lam):
    rng = np.random.default_rng(0)
    points = []
    # Source is smaller than N (gets upscaled), target is larger (gets downscaled).
    for name, shape in [("source.png", (10, 8, 3)), ("target.png", (100, 80, 3))]:
        pixels = rng.integers(0, 256, size=shape, dtype=np.uint8)
        path = tmp_path / name
        Image.fromarray(pixels).save(path)
        points.append(to_points(load_image(path, size=N), lam=lam))
    return points
