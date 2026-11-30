#!/usr/bin/env python3
"""Package the authenticated dashboard from one committed source revision."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

repo = Path(__file__).resolve().parents[1]

def git(*args):
    return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("revision")
    cli.add_argument("output",type=Path)
    args = cli.parse_args()
    commit = git("rev-parse","--verify",args.revision+"^{commit}")
    version = f"0.1~git{git('rev-list','--count',commit)}.{commit[:8]}"
    args.output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)/"pkg"
        data = root/"usr/share/opi-board-web"
        data.mkdir(parents=True)
        files = ["webui_server.py", "templates", "static", "config", "LICENSE",
                 *("core/"+name+".py" for name in ("board_status","bus_panel","config_loader","hardware_config","sx1262_spi"))]
        with subprocess.Popen(["git","-C",repo,"archive",commit,"--",*files],stdout=subprocess.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout,mode="r|") as archive:
                archive.extractall(data,filter="data")
            if proc.wait():
                raise RuntimeError("git archive failed")
        entry = root/"usr/bin/opi-board-web"
        entry.parent.mkdir(parents=True)
        entry.write_text('#!/bin/sh\nexec /usr/bin/python3 /usr/share/opi-board-web/webui_server.py "$@"\n')
        entry.chmod(0o755)
        info = root/"DEBIAN"
        info.mkdir()
        (info/"control").write_text(f"Package: opi-board-web\nVersion: {version}\nArchitecture: all\n"
            f"Depends: python3, python3-flask, python3-yaml, armbian-config-zero2w\n"
            f"Maintainer: shipmarty43 <shipmarty43@users.noreply.github.com>\nX-Source-Commit: {commit}\n"
            "Description: Authenticated Orange Pi board telemetry and hardware profile UI\n")
        (info/"md5sums").write_text("".join(f"{hashlib.md5(p.read_bytes()).hexdigest()}  {p.relative_to(root)}\n"
            for p in sorted(root.rglob("*")) if p.is_file() and info not in p.parents))
        output = args.output/f"opi-board-web_{version}_all.deb"
        subprocess.run(["dpkg-deb","--root-owner-group","--threads-max=1","--build",root,output],check=True,
                       env=os.environ | {"SOURCE_DATE_EPOCH":git("show","-s","--format=%ct",commit)})

if __name__ == "__main__":
    main()
