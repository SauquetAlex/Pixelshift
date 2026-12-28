# Pixelshift

Optimal transport to shift images: recolor one image with the colors of another, or rearrange its pixels into the other.

**Recolor**

| Source | Target | Result |
|:---:|:---:|:---:|
| ![Lion](docs/lion.png) | ![Space](docs/space.png) | ![Lion with the colors of space](docs/lion_to_space.png) |

**Rearrange**

| Match | Motion |
|:---:|:---:|
| ![Panther made of flamingo pixels](docs/flamingo_to_panther_match.png) | ![Flamingo pixels moving into a panther](docs/flamingo_to_panther.gif) |

## Usage

```bash
uv sync
uv run python cli.py transport imgs/lion.png imgs/space.png
uv run python cli.py match imgs/flamingo.png imgs/panther.png
uv run python cli.py motion imgs/flamingo.png imgs/panther.png --smooth --boomerang --scale 2
```

Results are saved in `outputs/`.

Sample images from [Unsplash](https://unsplash.com).
