"""File for manual testing of code."""

import sys
from pathlib import Path

import numpy as np
from PIL import Image

from pixelshift.prepare import load_image, to_points


def main() -> None:
    """Load image and prints points."""
    if len(sys.argv) < 1:
        raise ValueError("No path provided")

    path = sys.argv[1]
    size = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 512

    img = load_image(path, size=size)
    points = to_points(img, lam=0.0)
    with np.printoptions(precision=3, suppress=True, floatmode="fixed"):
        print(points)  # RGB lamb * row, lamb * col
        print(len(points))  # should be 512**2 = 262144

    # Save img in outputs/
    file_name = Path(path).name
    img = img.astype(np.uint8)
    Image.fromarray(img).save("outputs/" + file_name)


if __name__ == "__main__":
    main()
