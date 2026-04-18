#!/usr/bin/env python3

import argparse
from pathlib import Path
import shutil
import subprocess
import sys


def parse_args():
    parser = argparse.ArgumentParser(description="Render Graphviz .dot files to images.")
    parser.add_argument("input", help="A .dot file or a directory containing .dot files.")
    parser.add_argument(
        "--format",
        choices=["png", "svg", "pdf"],
        default="png",
        help="Output format. Default: png.",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Directory for rendered files. Defaults to the input file's directory or the input directory.",
    )
    return parser.parse_args()


def collect_dot_files(input_path: Path):
    if input_path.is_file():
        if input_path.suffix != ".dot":
            raise ValueError(f"{input_path} is not a .dot file")
        return [input_path]
    if input_path.is_dir():
        return sorted(input_path.glob("*.dot"))
    raise FileNotFoundError(f"Input path does not exist: {input_path}")


def render_file(dot_path: Path, output_dir: Path, output_format: str):
    output_path = output_dir / f"{dot_path.stem}.{output_format}"
    subprocess.run(
        ["dot", f"-T{output_format}", str(dot_path), "-o", str(output_path)],
        check=True,
    )
    return output_path


def main():
    args = parse_args()

    if shutil.which("dot") is None:
        print("Graphviz 'dot' command not found. Please install Graphviz first.", file=sys.stderr)
        return 1

    input_path = Path(args.input).resolve()
    dot_files = collect_dot_files(input_path)
    if not dot_files:
        print(f"No .dot files found in {input_path}", file=sys.stderr)
        return 1

    if args.output_dir is not None:
        output_dir = Path(args.output_dir).resolve()
    elif input_path.is_dir():
        output_dir = input_path
    else:
        output_dir = input_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    rendered = []
    for dot_file in dot_files:
        rendered.append(render_file(dot_file, output_dir, args.format))

    for output_path in rendered:
        print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
