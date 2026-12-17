"""Read-only Apple firmware observations. This diagnostic never connects to a phone."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import plistlib
import sys
import tempfile
from types import SimpleNamespace

import carrier_remote as remote
import carrier_payloads as p
import carrier_store as store
import carrier_native as native
import carrier_signature_audit as audit

remote.CHUNK = 12 * 1024**2
cases = json.loads(Path("models-24D5036h.json").read_text())
out = Path("observations")
out.mkdir()


def inspect(case, work=None):
    url = p.apple_url(case["url"])
    devices = [SimpleNamespace(product=d, hardware=b, build="24D5036h", version="27.4")
               for d, b in case["models"].items()]
    with remote.RemoteFirmware(url) as f:
        p.ensure(f.reader.size == case["bytes"], "IPSW size mismatch")
        raw = f.manifest()
        doc = plistlib.loads(raw)
        paths = {p.validate_manifest(doc, s) for s in devices}
        p.ensure(len(paths) == 1, "Different OS paths")
        image = paths.pop()
        candidates = [c for c in doc["BuildIdentities"] if c["Info"]["Variant"] in {
            "Developer Erase Install (IPSW)", "Developer Upgrade Install (IPSW)"}]
        digests = set()
        for s in devices:
            rows = [c for c in candidates if c.get("Ap,ProductType") == s.product
                    and c["Info"]["DeviceClass"].lower() == s.hardware.lower()]
            p.ensure(rows, "No exact developer identity for " + s.product)
            for c in rows:
                os_info = c["Manifest"]["OS"]
                p.ensure(c["Info"]["VariantContents"]["OS"] == "Development" and os_info["Trusted"] is True
                         and os_info["Info"]["Path"] == image and c["Info"]["BuildNumber"] == s.build,
                         "Wrong installation identity")
                digests.add(os_info["Digest"].hex())
        p.ensure(len(digests) == 1, "Not the same OS image")
        digest = digests.pop()
        print("OK", case["models"], store.digest(raw), image, digest, f.member(image, 64*1024**3).file_size)
        if work is None:
            (out / (store.digest(raw) + ".plist")).write_bytes(raw)
            return len(devices)
        encrypted = work / image
        receipt = f.download_image(image, encrypted)
    with encrypted.open("rb") as inp:
        actual = hashlib.file_digest(inp, "sha384").hexdigest()
    print("OS digest is SHA384 of encrypted file:", actual == digest, actual, receipt)
    ipsw = p.ensure_firmware_tools(work)
    p.command([ipsw, "fw", "aea", encrypted, "--output", work])
    dmg = encrypted.with_suffix("")
    p.ensure(dmg.is_file(), "Missing OS")
    encrypted.unlink()
    with dmg.open("rb") as inp:
        actual = hashlib.file_digest(inp, "sha384").hexdigest()
    print("OS digest is SHA384 of decrypted file:", actual == digest, actual)
    bundles = native.extract(dmg, work, native.prepare_tool(work, p.get_bytes, "7zip"), p.NAMES)
    print("PAIR", p.pair_digest(bundles))
    objects = {store.digest(raw):raw}
    metadata = {}
    for target, files in bundles.items():
        print(target, "production", {g:k["signature_valid"] for g,k in audit.check_signatures(files).items()})
        info, signatures = p._validate_files(target, files, development=True)
        print(target, info["CFBundleVersion"], "signed groups", sorted(signatures), "files", sorted(files))
        for s in devices:
            board = s.hardware.lower().removesuffix("ap")
            p.ensure(set(signatures)=={"common"} or any(board in g.lower().split("_") for g in signatures),
                     "Missing board override")
            p.ensure(p.version_tuple(info.get("MinimumOSVersion", "0"))<=p.version_tuple(s.version), "Wrong iOS")
        metadata[target] = dict(version=info["CFBundleVersion"], signature_groups=sorted(signatures),
                                files={k:store.digest(v) for k,v in files.items()})
        objects.update({store.digest(b):b for b in files.values()})
    for s in devices:
        entry = dict(device=p.identity(s), source_url=url, filesystem_image=image, manifest=store.digest(raw),
                     origin="firmware", sequence=0, bundles=metadata)
        data = store.encode({store.entry_key(entry["device"]):entry}, objects)
        store.decode(data)
        (out / (s.product + ".carrierpack")).write_bytes(data)
        print("Verified", s.product, len(data), store.digest(data))


if __name__ == "__main__":
    if sys.argv[1] == "manifests":
        with ThreadPoolExecutor(4) as executor:
            print("Apple manifest count", len(cases), "device count", sum(executor.map(inspect, cases)))
    else:
        with tempfile.TemporaryDirectory(dir=os.environ["CARRIER_PREP_TEMP"]) as folder:
            inspect(next(c for c in cases if sys.argv[1] in c["models"]), Path(folder))
