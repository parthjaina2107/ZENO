"""Inventory the private Windows Python environment during installer verification."""
import argparse
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import platform
import re
import sysconfig


def canonical(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def locked(text):
    pins = {}
    for line in text.replace("\r\n", "\n").replace("\\\n", " ").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        fields = line.split()
        name, separator, version = fields[0].partition("==")
        name = canonical(name)
        if (not separator or not name or not version or name in pins or len(fields) < 2
                or not all(re.fullmatch(r"--hash=sha256:[0-9a-f]{64}", f) for f in fields[1:])):
            raise ValueError(f"Invalid or duplicate hashed pin for {name}")
        pins[name] = version
    if not pins:
        raise ValueError("Empty dependency lock")
    return pins


def inventory(lock, distributions, site, installer_hash):
    expected = locked(lock.decode("utf-8-sig"))
    components, notices, missing = [], [], []
    for dist in sorted(distributions, key=lambda d: canonical(d.name)):
        name = canonical(dist.name)
        if expected.pop(name, None) != dist.version:
            raise ValueError(f"Unexpected distribution or version: {name} {dist.version}")
        component = {"type": "library", "name": name, "version": dist.version,
                     "purl": f"pkg:pypi/{name}@{dist.version}"}
        components.append(component)
        info = dist.metadata
        license_name = info.get("License-Expression") or info.get("License")
        if license_name and len(license_name) < 200 and license_name.strip().upper() != "UNKNOWN":
            component["licenses"] = [{"license": {"name": license_name.strip()}}]
        files = []
        for entry in sorted(dist.files or [], key=str):
            if (len(entry.parts) < 2 or not entry.parts[0].endswith(".dist-info")
                    or not (entry.parts[1] == "licenses" or
                            re.match(r"^(?:licen[sc]e|notice|copying|copyright)", entry.name, re.I))):
                continue
            base = (site / entry.parts[0]).resolve()
            path = Path(dist.locate_file(entry)).resolve()
            if base.parent != site or not path.is_relative_to(base):
                raise ValueError(f"Invalid notice path for {name}")
            data = path.read_bytes()
            if not data.strip():
                continue
            files.append({"file": str(entry), "sha256": digest(data),
                          "text": data.decode("utf-8", errors="replace")})
        if not files:
            missing.append(name)
        notices.append({"package": name, "version": dist.version, "files": files})
    if expected:
        raise ValueError(f"Missing distributions: {sorted(expected)}")
    bom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
           "metadata": {"component": {"type": "application", "name": "ZENO Windows installer",
                                      "version": "0.9.0", "hashes": [{"alg": "SHA-256", "content": installer_hash}]},
                        "properties": [{"name": "zeno:windows-lock-sha256", "value": digest(lock)},
                                       {"name": "zeno:python", "value": platform.python_version()}]},
           "components": components}
    return bom, {"missing_dist_info_notices": missing, "distributions": notices}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    exe = here.parent / "installers" / "ZENO-Setup-x64.exe"
    site = Path(sysconfig.get_path("purelib")).resolve()
    bom, notices = inventory((here.parent / "packaging/windows/requirements.lock").read_bytes(),
                             metadata.distributions(path=[str(site)]), site, digest(exe.read_bytes()))
    args.output.mkdir(exist_ok=False)
    for filename, report in (("windows.cdx.json", bom), ("python-notices.json", notices)):
        (args.output / filename).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {len(bom['components'])} locked distributions. "
          f"Missing dist-info notices: {len(notices['missing_dist_info_notices'])}.")


if __name__ == "__main__":
    main()
