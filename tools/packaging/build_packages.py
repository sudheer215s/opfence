#!/usr/bin/env python3
"""Turn Opfence's GoReleaser archives into PyPI wheels and npm packages.

The packages hold the same binaries as the GitHub release, so what people get
from pip or npm is what the release's checksums and attestations describe.
Standard library only.

    python3 -I build_packages.py --assets DIR --tag v0.1.0 --out DIR \
        --readme README.md --license LICENSE

Writes:
    OUT/wheels/opfence-<version>-py3-none-<platform>.whl
    OUT/npm/<platform package>/    one folder per platform, publish these first
    OUT/npm/opfence/               the main package, publish this last

A wheel installs the Go binary itself as the `opfence` command (under
.data/scripts), with no Python wrapper. `opfence setup` records the path of the
running binary in the agent's settings, so that path should be the stable one
in the environment's bin folder.
"""
import argparse
import base64
import hashlib
import json
import pathlib
import re
import shutil
import stat
import tarfile
import zipfile

NAME = "opfence"
SUMMARY = "Decides which cloud API and MCP tool calls an AI coding agent may make"
SCOPE = "@opfence"

# Match .goreleaser.yaml: GoReleaser skips windows/arm64.
# The macOS version is the oldest the release's Go runs on. Check it with
# `otool -l opfence | grep -A4 LC_BUILD_VERSION` when the release's Go changes.
TARGETS = [
    {"goos": "darwin", "goarch": "arm64", "wheels": ["macosx_13_0_arm64"], "os": "darwin", "cpu": "arm64"},
    {"goos": "darwin", "goarch": "amd64", "wheels": ["macosx_13_0_x86_64"], "os": "darwin", "cpu": "x64"},
    # The binary is static (CGO_ENABLED=0), so it runs on glibc and musl alike.
    {"goos": "linux", "goarch": "amd64", "wheels": ["manylinux_2_17_x86_64", "musllinux_1_2_x86_64"], "os": "linux", "cpu": "x64"},
    {"goos": "linux", "goarch": "arm64", "wheels": ["manylinux_2_17_aarch64", "musllinux_1_2_aarch64"], "os": "linux", "cpu": "arm64"},
    {"goos": "windows", "goarch": "amd64", "wheels": ["win_amd64"], "os": "win32", "cpu": "x64"},
]

# The npm shim. On any failure to start the binary it exits 2, which agents'
# hooks read as "block". Signals go to the binary, since `opfence run` must see
# SIGTERM and SIGHUP to end its session; Ctrl-C reaches both from the terminal.
SHIM = r"""#!/usr/bin/env node
"use strict";
const { spawn } = require("node:child_process");
const os = process.platform === "win32" ? "windows" : process.platform;
const arch = process.arch === "x64" ? "amd64" : process.arch;
const pkg = `@opfence/${os}-${arch}`;
const exe = process.platform === "win32" ? "opfence.exe" : "opfence";
let bin;
try {
  bin = require.resolve(`${pkg}/bin/${exe}`);
} catch {
  console.error(
    `opfence: no binary for ${process.platform}/${process.arch}: ${pkg} is not installed.\n` +
      "Reinstall without --no-optional or --omit=optional, or see " +
      "https://github.com/REPO#install"
  );
  process.exit(2);
}
const child = spawn(bin, process.argv.slice(2), { stdio: "inherit" });
for (const s of ["SIGTERM", "SIGHUP", "SIGINT"]) {
  process.on(s, () => {
    if (s !== "SIGINT") child.kill(s);
  });
}
child.on("error", (e) => {
  console.error(`opfence: ${e.message}`);
  process.exit(2);
});
child.on("exit", (code, signal) => {
  if (signal) {
    process.removeAllListeners(signal);
    process.kill(process.pid, signal);
    return;
  }
  process.exit(code === null ? 2 : code);
});
"""


def versions(tag):
    """Return (release version, npm version, PEP 440 version) for a tag."""
    m = re.fullmatch(r"v(\d+\.\d+\.\d+)(?:-(alpha|beta|rc)\.(\d+))?", tag)
    if not m:
        raise SystemExit(f"tag {tag!r} is not vX.Y.Z or vX.Y.Z-(alpha|beta|rc).N")
    base, pre, num = m.groups()
    if not pre:
        return base, base, base
    release = f"{base}-{pre}.{num}"
    return release, release, f"{base}{ {'alpha': 'a', 'beta': 'b', 'rc': 'rc'}[pre] }{num}"


def binary_from(assets, release, target):
    """Read the binary out of a target's release archive."""
    stem = f"{NAME}_{release}_{target['goos']}_{target['goarch']}"
    if target["goos"] == "windows":
        with zipfile.ZipFile(assets / f"{stem}.zip") as z:
            return z.read(f"{NAME}.exe")
    with tarfile.open(assets / f"{stem}.tar.gz") as t:
        return t.extractfile(NAME).read()


def write_wheel(out, version, tag, binary, is_windows, readme, licence, repo):
    data, info = f"{NAME}-{version}.data", f"{NAME}-{version}.dist-info"
    exe = f"{NAME}.exe" if is_windows else NAME
    meta = (
        f"Metadata-Version: 2.4\nName: {NAME}\nVersion: {version}\nSummary: {SUMMARY}\n"
        f"Project-URL: Homepage, https://github.com/{repo}\n"
        "License-Expression: Apache-2.0\nLicense-File: LICENSE\n"
        f"Description-Content-Type: text/markdown\n\n{readme}"
    )
    wheel = f"Wheel-Version: 1.0\nGenerator: opfence-release\nRoot-Is-Purelib: false\nTag: py3-none-{tag}\n"
    files = [
        (f"{data}/scripts/{exe}", binary, 0o755),
        (f"{info}/licenses/LICENSE", licence, 0o644),
        (f"{info}/METADATA", meta.encode(), 0o644),
        (f"{info}/WHEEL", wheel.encode(), 0o644),
    ]
    path = out / f"{NAME}-{version}-py3-none-{tag}.whl"
    record = []

    def add(z, name, content, mode):
        zi = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
        zi.external_attr = (stat.S_IFREG | mode) << 16
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, content)

    with zipfile.ZipFile(path, "w") as z:
        for name, content, mode in files:
            add(z, name, content, mode)
            digest = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).rstrip(b"=").decode()
            record.append(f"{name},sha256={digest},{len(content)}")
        record.append(f"{info}/RECORD,,")
        add(z, f"{info}/RECORD", ("\n".join(record) + "\n").encode(), 0o644)
    return path


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def write_npm_platform(root, version, target, binary, licence, repo_url):
    pkg_name = f"{SCOPE}/{target['goos']}-{target['goarch']}"
    folder = root / f"{target['goos']}-{target['goarch']}"
    (folder / "bin").mkdir(parents=True)
    exe = folder / "bin" / (f"{NAME}.exe" if target["goos"] == "windows" else NAME)
    exe.write_bytes(binary)
    exe.chmod(0o755)
    (folder / "LICENSE").write_bytes(licence)
    (folder / "README.md").write_text(
        f"# {pkg_name}\n\nThe opfence binary for {target['os']}/{target['cpu']}. Install `{NAME}` instead; it picks this package for you.\n"
    )
    write_json(folder / "package.json", {
        "name": pkg_name,
        "version": version,
        "description": f"The opfence binary for {target['os']}/{target['cpu']}",
        "license": "Apache-2.0",
        "repository": {"type": "git", "url": repo_url},
        "os": [target["os"]],
        "cpu": [target["cpu"]],
        "files": ["bin/"],
    })
    return pkg_name


def write_npm_main(root, version, platform_packages, readme, licence, repo, repo_url):
    folder = root / NAME
    (folder / "bin").mkdir(parents=True)
    shim = folder / "bin" / f"{NAME}.js"
    shim.write_text(SHIM.replace("REPO", repo))
    shim.chmod(0o755)
    (folder / "LICENSE").write_bytes(licence)
    (folder / "README.md").write_text(readme)
    write_json(folder / "package.json", {
        "name": NAME,
        "version": version,
        "description": SUMMARY,
        "license": "Apache-2.0",
        "homepage": f"https://github.com/{repo}",
        "repository": {"type": "git", "url": repo_url},
        "bin": {NAME: f"bin/{NAME}.js"},
        "files": ["bin/"],
        "engines": {"node": ">=18"},
        "optionalDependencies": {p: version for p in platform_packages},
    })


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--assets", required=True, type=pathlib.Path, help="folder with the release's archives")
    ap.add_argument("--tag", required=True, help="release tag, such as v0.1.0 or v0.1.0-rc.1")
    ap.add_argument("--out", required=True, type=pathlib.Path)
    ap.add_argument("--readme", required=True, type=pathlib.Path)
    ap.add_argument("--license", required=True, type=pathlib.Path)
    ap.add_argument("--repo", default="sudheer215s/opfence", help="GitHub owner/name")
    args = ap.parse_args()

    release, npm_version, py_version = versions(args.tag)
    readme, licence = args.readme.read_text(), args.license.read_bytes()
    # npm's trusted publishing requires this to match the repository exactly.
    repo_url = f"git+https://github.com/{args.repo}.git"

    if args.out.exists():
        shutil.rmtree(args.out)
    wheels, npm = args.out / "wheels", args.out / "npm"
    wheels.mkdir(parents=True)
    npm.mkdir()

    platform_packages = []
    for target in TARGETS:
        binary = binary_from(args.assets, release, target)
        for tag in target["wheels"]:
            print(write_wheel(wheels, py_version, tag, binary, target["goos"] == "windows", readme, licence, args.repo))
        pkg = write_npm_platform(npm, npm_version, target, binary, licence, repo_url)
        platform_packages.append(pkg)
        print(pkg)
    write_npm_main(npm, npm_version, platform_packages, readme, licence, args.repo, repo_url)
    print(NAME)


if __name__ == "__main__":
    main()
