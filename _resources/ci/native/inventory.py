#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
import subprocess


def port_directories(repository):
    output = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "*/Portfile"], cwd=repository
    )
    return sorted({str(Path(p.decode()).parent).replace("\\", "/")
                   for p in output.split(b"\0") if p and p.count(b"/") == 2})


def select_ports(available, selection):
    if selection == "all":
        return available
    requested = sorted(set(selection.split(",")))
    unknown = set(requested) - set(available)
    if unknown:
        raise ValueError("Unknown Portfile directories: " + ", ".join(sorted(unknown)))
    return requested


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--ports", default="all")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    available = port_directories(args.repository)
    selected = select_ports(available, args.ports)
    if not selected:
        raise ValueError("No tracked Portfiles selected")
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "port-directories.txt").write_text("\n".join(selected) + "\n")
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=args.repository, text=True).strip()
    (args.output / "inventory.json").write_text(json.dumps({
        "revision": revision, "scope": args.ports,
        "tracked_portfiles": len(available), "selected_portfiles": len(selected),
        "targets": ["10.5", "10.6"],
        "coverage": "Default variants and all indexed subports; native builds required",
    }, indent=2) + "\n")
    print(f"Selected {len(selected)} of {len(available)} tracked Portfiles")


if __name__ == "__main__":
    main()
