"""Copy the planetary descent starter to a new directory outside this skill."""
import argparse
from pathlib import Path
from shutil import copyfile


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "assets" / "shot"
DIRECTORIES = (
    "assets/juno", "build/bg", "build/suit", "build/final", "build/tests",
    "review/thumbs", "src", "refs", "tools",
)


def stage(destination):
    """Stage only source files. Leave any existing destination intact."""
    destination = destination.expanduser()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Choose a new directory. The destination already exists.")
    target = destination.resolve()
    if ROOT in target.parents:
        raise ValueError("Choose a destination outside this skill.")
    files = {
        "LICENSE": ROOT / "LICENSE",
        "pipeline.md": ROOT / "references" / "pipeline.md",
        "requirements.txt": TEMPLATE / "requirements.txt",
        "refs/LICENSE": TEMPLATE / "refs" / "LICENSE",
        "refs/curves.py": TEMPLATE / "refs" / "curves.py",
        "tools/check_cut.py": TEMPLATE / "tools" / "check_cut.py",
    }
    for path in (TEMPLATE / "src").iterdir():
        if path.suffix in {".py", ".metal", ".mm", ".sh"}:
            files["src/" + path.name] = path
    for path in files.values():
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"Missing or linked template file {path.name}")
    target.mkdir(parents=True, exist_ok=False)
    for directory in DIRECTORIES:
        (target / directory).mkdir(parents=True)
    for name, source in files.items():
        copyfile(source, target / name)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New shot directory")
    args = parser.parse_args()
    try:
        target = stage(args.directory)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(target)
    print("Created a source-only Jupiter starter. Read pipeline.md for setup and credits.")
    print("Supply both world maps or adapt the loader and shaders before rendering.")
    print("For another planet, update the flight, gestures, lighting, sound, names, credits and QA cues.")


if __name__ == "__main__":
    main()
