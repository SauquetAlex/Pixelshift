"""File for manual testing of code."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

from pixelshift.pipeline import animate, color_shift, rearrange
from pixelshift.prepare import load_image, to_points
from pixelshift.render import save_gif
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
            parallel=True,
        )

    img = moved[:, :3].reshape(args.size, args.size, 3)
    save(img, f"{Path(args.source).stem}_to_{Path(args.target).stem}.png")

    if args.gif:
        frames = color_shift(source, moved, args.size, args.frames, verbose=True)
        path = f"outputs/{Path(args.source).stem}_to_{Path(args.target).stem}_color.gif"
        save_gif(frames, path, boomerang=True)
        print(f"Saved {path}")


def match_pixels(args: argparse.Namespace) -> None:
    """Rearrange the source pixels to look like the target."""
    result = rearrange(
        args.source,
        args.target,
        size=args.size,
        lam=args.lam,
        iterations=args.iter,
        batch_size=args.batch_size,
        k=args.k,
        parallel=not args.no_parallel,
        verbose=True,
    )
    save(
        result["still"],
        f"{Path(args.source).stem}_to_{Path(args.target).stem}_match.png",
    )


def motion(args: argparse.Namespace) -> None:
    """Save a GIF of the source pixels flying to their matched positions."""
    result = rearrange(
        source_image=args.source,
        target_image=args.target,
        size=args.size,
        lam=args.lam,
        parallel=True,
        verbose=True,
    )
    frames = animate(
        result["taken_by"],
        result["colors"],
        size=args.size,
        n_frames=args.frames,
        scale=args.scale,
        smooth=args.smooth,
        parallel=True,
        verbose=True,
        fluid=args.fluid,
    )

    Path("outputs").mkdir(exist_ok=True)
    path = f"outputs/{Path(args.source).stem}_to_{Path(args.target).stem}.gif"
    print("Saving GIF...")
    save_gif(frames, path, boomerang=args.boomerang)
    print(f"Saved {path}")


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
    p.add_argument("--gif", action="store_true", help="also save the color shift")
    p.add_argument("--frames", type=int, default=60)
    p.set_defaults(func=transport)

    p = sub.add_parser("match", help="rearrange source pixels to look like target")
    p.add_argument("source")
    p.add_argument("target")
    p.add_argument("--size", type=int, default=512)
    p.add_argument("--iter", type=int, default=100)
    p.add_argument("--batch_size", type=int, default=4)
    p.add_argument("--k", type=int, default=16)
    p.add_argument("--lam", type=float, default=0.1)
    p.add_argument("--no_parallel", action="store_true")
    p.set_defaults(func=match_pixels)

    p = sub.add_parser("motion", help="save a rough GIF of the pixels moving")
    p.add_argument("source")
    p.add_argument("target")
    p.add_argument("--size", type=int, default=128)
    p.add_argument("--lam", type=float, default=0.1)
    p.add_argument("--frames", type=int, default=60)
    p.add_argument("--smooth", action="store_true")
    p.add_argument("--scale", type=int, default=3)
    p.add_argument("--boomerang", action="store_true")
    p.add_argument("--fluid", action="store_true")
    p.set_defaults(func=motion)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
