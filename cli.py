"""File for manual testing of code."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

from pixelshift.match import match
from pixelshift.prepare import load_image, to_points
from pixelshift.transport import sinkhorn_optimal_transport, sliced_optimal_transport


def save(img: np.ndarray, name: str) -> None:
    """Save an RGB grid in outputs/."""
    Path("outputs").mkdir(exist_ok=True)
    Image.fromarray(img.clip(0, 255).astype(np.uint8)).save(f"outputs/{name}")
    print(f"Saved outputs/{name}")


def prepare(args: argparse.Namespace) -> None:
    """Load image and print points."""
    img = load_image(args.path, size=args.size)
    points = to_points(img, lam=args.lam)
    with np.printoptions(precision=3, suppress=True, floatmode="fixed"):
        print(points)  # R, G, B, lam * row, lam * col
        print(len(points))  # should be size**2
    save(img, Path(args.path).name)


def transport(args: argparse.Namespace) -> None:
    """Move the source colors towards the target colors."""
    source = to_points(load_image(args.source, size=args.size), lam=0)[:, :3]
    target = to_points(load_image(args.target, size=args.size), lam=0)[:, :3]
    if args.use_sinkhorn:
        moved = sinkhorn_optimal_transport(
            source,
            target,
            iter=args.iter,
            verbose=True,
        )
    else:
        moved = sliced_optimal_transport(
            source,
            target,
            iter=args.iter,
            batch_size=args.batch_size,
            verbose=True,
            interpolate=args.interpolate,
        )

    img = moved[:, :3].reshape(args.size, args.size, 3)
    save(img, f"{Path(args.source).stem}_to_{Path(args.target).stem}.png")


def match_pixels(args: argparse.Namespace) -> None:
    """Rearrange the source pixels to look like the target."""
    source = to_points(load_image(args.source, size=args.size), lam=args.lam)
    target = to_points(load_image(args.target, size=args.size), lam=args.lam)
    moved = sliced_optimal_transport(
        source,
        target,
        iter=args.iter,
        batch_size=args.batch_size,
        verbose=True,
        parallel=not args.no_parallel,
    )

    # taken_by[j] is the source pixel that lands at position j
    taken_by = match(
        moved, target, k=args.k, verbose=True, parallel=not args.no_parallel
    )
    # Gets RGB channels only
    img = source[taken_by, :3].reshape(args.size, args.size, 3)
    save(img, f"{Path(args.source).stem}_to_{Path(args.target).stem}_match.png")


def main() -> None:
    """Run the chosen subcommand."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("prepare", help="load an image and print its points")
    p.add_argument("path")
    p.add_argument("--size", type=int, default=512)
    p.add_argument("--lam", type=float, default=0.0)
    p.set_defaults(func=prepare)

    p = sub.add_parser("transport", help="move source colors towards target")
    p.add_argument("source")
    p.add_argument("target")
    p.add_argument("--size", type=int, default=512)
    p.add_argument("--iter", type=int, default=100)
    p.add_argument("--batch_size", type=int, default=4)
    p.add_argument("--interpolate", type=float, default=1.0)
    p.add_argument("--use_sinkhorn", action="store_true")
    p.set_defaults(func=transport)

    p = sub.add_parser("match", help="rearrange source pixels to look like target")
    p.add_argument("source")
    p.add_argument("target")
    p.add_argument("--size", type=int, default=512)
    p.add_argument("--iter", type=int, default=100)
    p.add_argument("--batch_size", type=int, default=4)
    p.add_argument("--k", type=int, default=16)
    p.add_argument("--lam", type=float, default=0.1)
    p.add_argument("--no_parallel", action="store_true", help="use a single core")
    p.set_defaults(func=match_pixels)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
