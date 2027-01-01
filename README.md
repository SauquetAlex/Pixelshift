# Pixelshift

Pixelshift rearranges the pixels of one image to look like another, using optimal transport (OT).

## How it works

Pixels are matched with [sliced OT](https://rreusser.github.io/notebooks/sliced-optimal-transport/): sort both images along a random direction, pair the pixels in order, move each one a little toward its match, and repeat. It's approximate, but fast even on large images.

[Sinkhorn algorithm](https://michielstock.github.io/blog/posts/2017/2017-11-5-OptimalTransport/) (`--use_sinkhorn`) is an alternative that yields slightly better results, but is slower and requires more memory.

## Why I made this

I found [obamify](https://github.com/Spu7Nix/obamify), which rearranges any picture into Obama. Its optimal solver was slow, so I wanted to see if another one could handle large images quickly.

## Recolor

Shifting the colors of one image to match another's, while keeping the picture itself.

| Source | Target | Result |
|:---:|:---:|:---:|
| ![Lion](docs/lion.png) | ![Space](docs/space.png) | ![Lion with the colors of space](docs/lion_to_space.png) |

## Rearrange

Moving pixels around to optimally convert one image into another.

| Source | Target | Match | Motion |
|:---:|:---:|:---:|:---:|
| ![Flamingo](docs/flamingo.png) | ![Panther](docs/panther.png) | ![Panther made of flamingo pixels](docs/flamingo_to_panther_match.png) | ![Flamingo pixels moving into a panther](docs/flamingo_to_panther.gif) |

## Usage

```bash
uv sync
uv run python cli.py transport imgs/lion.png imgs/space.png
uv run python cli.py match imgs/flamingo.png imgs/panther.png
uv run python cli.py motion imgs/flamingo.png imgs/panther.png --smooth --boomerang --size 256 --scale 2
```

Results are saved in `outputs/`.

## Website

`web/` runs Pixelshift in the browser with [Pyodide](https://pyodide.org). No server needed.

```bash
uv run python scripts/build_web.py            # after changing src/
uv run python -m http.server 8000 --directory web
```

The build script copies the wheel into `web/` and writes `web/version.js`. Then open <http://localhost:8000>.

Sample images from [Unsplash](https://unsplash.com).
