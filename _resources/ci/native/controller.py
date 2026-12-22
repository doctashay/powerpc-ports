#!/usr/bin/env python3
import argparse
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile


def required(name):
    value = os.environ.get(name, "")
    if not value:
        raise ValueError(f"Missing configuration: {name}")
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=["10.5", "10.6"], required=True)
    parser.add_argument("--architecture", choices=["powerpc", "intel"], required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    host, user, prefix = (required(key) for key in ("BUILD_HOST", "BUILD_USER", "BUILD_PREFIX"))
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", host):
        raise ValueError("Invalid build host")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", user):
        raise ValueError("Invalid SSH user")
    if not re.fullmatch(r"/opt/ppcports-ci-[A-Za-z0-9_-]+", prefix):
        raise ValueError("Build prefix must be an isolated /opt/ppcports-ci-NAME installation")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    run_id = os.environ.get("GITHUB_RUN_ID", "local")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "1")
    if not re.fullmatch(r"[A-Za-z0-9-]+", run_id + attempt):
        raise ValueError("Invalid run identifier")
    remote = f"/var/tmp/ppcports-ci/{run_id}-{attempt}-{args.version}-{revision[:12]}"
    args.output.mkdir(parents=True, exist_ok=True)
    result = 1
    with tempfile.TemporaryDirectory(prefix="ppcports-ci-") as scratch:
        scratch = Path(scratch)
        key, hosts = scratch / "key", scratch / "known_hosts"
        for path, value in [(key, required("SSH_PRIVATE_KEY")), (hosts, required("SSH_KNOWN_HOSTS"))]:
            path.write_text(value.rstrip() + "\n")
            path.chmod(0o600)
        options = ["-i", str(key), "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
                   "-o", "StrictHostKeyChecking=yes", "-o", f"UserKnownHostsFile={hosts}",
                   "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=30",
                   "-o", "ServerAliveCountMax=3"]
        ssh = ["ssh", *options, "-l", user, host]
        archive = scratch / "source.tar.gz"
        subprocess.run(["git", "archive", "--format=tar.gz", "-o", str(archive), revision], check=True)
        subprocess.run([*ssh, f"mkdir -p {shlex.quote(remote)}/tree {shlex.quote(remote)}/results"], check=True)
        subprocess.run(["scp", *options, str(archive), f"{user}@{host}:{remote}/source.tar.gz"], check=True)
        subprocess.run(["scp", *options, str(args.inventory),
                        f"{user}@{host}:{remote}/port-directories.txt"], check=True)
        setup = (f"tar -xzf {shlex.quote(remote)}/source.tar.gz -C {shlex.quote(remote)}/tree && "
                 f"cp {shlex.quote(remote)}/port-directories.txt {shlex.quote(remote)}/tree/ci-port-directories.txt")
        subprocess.run([*ssh, setup], check=True)
        command = shlex.join(["sudo", "-n", "/bin/bash", f"{remote}/tree/_resources/ci/native/build.sh",
                              f"{remote}/tree", prefix, args.version, args.architecture, f"{remote}/results"])
        try:
            with (args.output / "controller.log").open("wb") as log:
                result = subprocess.run([*ssh, command], stdout=log, stderr=subprocess.STDOUT).returncode
        finally:
            with (args.output / "native-results.tar.gz").open("wb") as archive:
                fetched = subprocess.run([*ssh, f"tar -czf - -C {shlex.quote(remote)}/results ."],
                                         stdout=archive).returncode
            if fetched:
                result = result or fetched
        (args.output / "exit-status.txt").write_text(f"{result}\n")
        (args.output / "revision.txt").write_text(revision + "\n")
    raise SystemExit(result)


if __name__ == "__main__":
    main()
