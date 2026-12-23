# Pixelshift

Sliced optimal transport to shift images: recolor one image with the colors of another.

| Source | Target | Result |
|:---:|:---:|:---:|
| ![Lion](docs/lion.png) | ![Space](docs/space.png) | ![Lion with the colors of space](docs/lion_to_space.png) |

## Usage

```bash
uv sync
uv run python cli.py transport imgs/lion.png imgs/space.png
```

The result is saved in `outputs/`.

Sample images from [Unsplash](https://unsplash.com).
