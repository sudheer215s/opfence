"""Tests for build_packages.py: python3 -I tools/packaging/build_packages_test.py"""
import base64
import hashlib
import importlib.util
import io
import json
import pathlib
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE / "build_packages.py"
spec = importlib.util.spec_from_file_location("build_packages", SCRIPT)
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)


def content(target):
    return f"binary for {target['goos']}/{target['goarch']}".encode()


def fake_release(folder, version):
    """Write archives named and laid out as GoReleaser's."""
    for t in bp.TARGETS:
        stem = f"opfence_{version}_{t['goos']}_{t['goarch']}"
        if t["goos"] == "windows":
            with zipfile.ZipFile(folder / f"{stem}.zip", "w") as z:
                z.writestr("opfence.exe", content(t))
        else:
            with tarfile.open(folder / f"{stem}.tar.gz", "w:gz") as tar:
                info = tarfile.TarInfo("opfence")
                info.size = len(content(t))
                tar.addfile(info, io.BytesIO(content(t)))


class Versions(unittest.TestCase):
    def test_tags(self):
        self.assertEqual(bp.versions("v0.1.0"), ("0.1.0", "0.1.0", "0.1.0"))
        self.assertEqual(bp.versions("v0.1.0-rc.2"), ("0.1.0-rc.2", "0.1.0-rc.2", "0.1.0rc2"))
        for bad in ["0.1.0", "v0.1", "v0.1.0-rc1", "v0.1.0-dev.1", "v0.1.0\n", "v0.1.0; rm x"]:
            with self.assertRaises(SystemExit, msg=bad):
                bp.versions(bad)


class Packages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        assets = root / "assets"
        assets.mkdir()
        fake_release(assets, "0.1.0-rc.1")
        (root / "README.md").write_text("# Opfence\n")
        (root / "LICENSE").write_text("licence\n")
        cls.out = root / "out"
        subprocess.run([sys.executable, "-I", SCRIPT, "--assets", assets, "--tag", "v0.1.0-rc.1", "--out", cls.out,
                        "--readme", root / "README.md", "--license", root / "LICENSE"], check=True, stdout=subprocess.DEVNULL)

    def test_wheels(self):
        want = {f"opfence-0.1.0rc1-py3-none-{w}.whl": t for t in bp.TARGETS for w in t["wheels"]}
        self.assertEqual({p.name for p in (self.out / "wheels").iterdir()}, set(want))
        for name, target in want.items():
            with zipfile.ZipFile(self.out / "wheels" / name) as z:
                exe = "opfence-0.1.0rc1.data/scripts/opfence" + (".exe" if target["goos"] == "windows" else "")
                self.assertEqual(z.read(exe), content(target))
                self.assertEqual(z.getinfo(exe).external_attr >> 16 & 0o777, 0o755)
                # pip checks each file against RECORD.
                record = z.read("opfence-0.1.0rc1.dist-info/RECORD").decode().splitlines()
                self.assertEqual(len(record), len(z.namelist()))
                for path, digest, _ in (line.rsplit(",", 2) for line in record[:-1]):
                    sha = base64.urlsafe_b64encode(hashlib.sha256(z.read(path)).digest()).rstrip(b"=").decode()
                    self.assertEqual(digest, "sha256=" + sha)

    def test_npm(self):
        npm = self.out / "npm"
        main = json.loads((npm / "opfence" / "package.json").read_text())
        platforms = {}
        for t in bp.TARGETS:
            folder = npm / f"{t['goos']}-{t['goarch']}"
            pkg = json.loads((folder / "package.json").read_text())
            self.assertEqual((pkg["os"], pkg["cpu"]), ([t["os"]], [t["cpu"]]))
            exe = folder / "bin" / ("opfence.exe" if t["goos"] == "windows" else "opfence")
            self.assertEqual(exe.read_bytes(), content(t))
            self.assertTrue(exe.stat().st_mode & 0o100, "npm keeps the mode it is given")
            platforms[pkg["name"]] = pkg["version"]
        self.assertEqual(main["optionalDependencies"], platforms)
        self.assertEqual(set(platforms.values()) | {main["version"]}, {"0.1.0-rc.1"})
        self.assertEqual(main["repository"]["url"], "git+https://github.com/sudheer215s/opfence.git")

    def test_targets_are_what_goreleaser_builds(self):
        cfg = (HERE.parents[1] / ".goreleaser.yaml").read_text()
        goos, goarch = (re.search(rf"^    {k}: \[(.+)\]$", cfg, re.M)[1].split(", ") for k in ("goos", "goarch"))
        ignored = set(re.findall(r"- goos: (\w+)\n\s+goarch: (\w+)", cfg))
        built = {(o, a) for o in goos for a in goarch} - ignored
        self.assertEqual({(t["goos"], t["goarch"]) for t in bp.TARGETS}, built)


if __name__ == "__main__":
    unittest.main()
