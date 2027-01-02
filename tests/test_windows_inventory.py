from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.windows_inventory import inventory, locked

PIN = "Some_pkg==1.0 --hash=sha256:" + "a" * 64


def package(site):
    entry = Path("some_pkg-1.0.dist-info/licenses/LICENSE")
    path = site / entry
    path.parent.mkdir(parents=True)
    path.write_bytes(b"sample license")
    return SimpleNamespace(name="some.pkg", version="1.0", files=[entry],
                           metadata={"License-Expression": "MIT"}, locate_file=site.joinpath)


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_compare_installed_and_capture_notices(tmp_path, ending):
    dist = package(tmp_path)
    lock = PIN.replace(" ", " \\" + ending + "    ").encode()
    bom, notices = inventory(lock, [dist], tmp_path, "a" * 64)
    assert bom["components"][0]["purl"] == "pkg:pypi/some-pkg@1.0"
    assert notices["distributions"][0]["files"][0]["text"] == "sample license"
    assert not notices["missing_dist_info_notices"]
    dist.files = []
    assert inventory(lock, [dist], tmp_path, "a" * 64)[1]["missing_dist_info_notices"] == ["some-pkg"]


@pytest.mark.parametrize("bad", ["", "demo==1", "demo==1 --hash=sha256:1", PIN + "\n" + PIN])
def test_reject_invalid_lock(bad):
    with pytest.raises(ValueError):
        locked(bad)


def test_reject_drift_and_outside_files(tmp_path):
    dist = package(tmp_path)
    for packages in ([], [dist, dist]):
        with pytest.raises(ValueError):
            inventory(PIN.encode(), packages, tmp_path, "a" * 64)
    dist.version = "2"
    with pytest.raises(ValueError):
        inventory(PIN.encode(), [dist], tmp_path, "a" * 64)
    dist.version = "1.0"
    dist.files = [Path("some_pkg-1.0.dist-info/../../LICENSE")]
    with pytest.raises(ValueError, match="Invalid notice path"):
        inventory(PIN.encode(), [dist], tmp_path, "a" * 64)
