"""Compare a clean live enrollment with the original authenticated shipped pair."""
import io
import os
from pathlib import Path
import tempfile
from unittest.mock import patch
import zipfile

import carrier_switch as cli
import carrier_payloads as p
import carrier_remote
import carrier_store as store

state = cli.State("iPhone12,8", "D79AP", "27.4", "24D5036h", [
    {"CFBundleIdentifier": cli.TARGETS["wholesale"], "CFBundleVersion": "74.0"}],
    imsi="310240123456789", iccid="8901260000000000000", gid1="6910")
url = "https://updates.cdn-apple.com/2026WinterSeed/344982e3-c448-4197-a6f9-3de7327d6de5/iPhone12,8_27.4_24D5036h_Restore.ipsw"
carrier_remote.CHUNK = 12 * 1024**2
original = {t: cli.load_files(t, state) for t in p.NAMES}
with tempfile.TemporaryDirectory(dir=os.environ['CARRIER_PREP_TEMP']) as d:
    # Remove all pre-existing development approvals. Do not mock the
    # network, firmware utilities, OS digest, Apple keys or signatures.
    with patch.object(p, "_portable_seeds", return_value=frozenset()), patch.object(cli, "ROOT", Path(d)):
        p.ensure(not p._portable_seeds(), "Expected no prior trust")
        p.ensure(not (cli.ROOT / "bundled.carrierpack").exists(), "Unexpected fallback")
        p.setup_device(cli.ROOT, state, url=url)
        entries, _ = store.read(p.cache_path(cli.ROOT))
        p.ensure(next(iter(entries.values())).get("firmware_proof"), "No local proof")
        print("Fresh developer image and all carrier groups verified by", cli.RELEASE)
        with patch("urllib.request.urlopen", side_effect=AssertionError("Must be offline after setup")):
            p.setup_device(cli.ROOT, state)
            for t in p.NAMES:
                p.ensure(cli.load_files(t, state) == original[t], "Mismatch with independently verified files")
                with zipfile.ZipFile(io.BytesIO(cli.make_package(state, t))) as z:
                    recovered = {n.split("/",2)[2]: z.read(n) for n in z.namelist() if not n.endswith("/")}
                p.ensure(recovered == original[t], "Package bytes changed")
                print(t, "live firmware matches included originals and offline IPCC")
