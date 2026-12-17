# Universal iPhone coverage for iOS 27.4 beta (24D5036h)

The [restore catalog](https://github.com/ThomasPServo/LightSpeedSwap/blob/87d3197133ad8944d34fbbe3fab1f02071ca956b/models-24D5036h.json) lists 35 iPhone identifiers and 31 Apple IPSWs.
The [manifest check](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/50165145838/job/154698239457)
matched the product, board, iOS version and build for every device.
Both developer install variants pointed to the same OS image for each device.
The iPhone 11 Pro and Pro Max share an image, as do the 12 and 12 Pro.
The third shared image covers `iPhone19,2`, `iPhone19,3` and `iPhone19,7`.
Each device still has its own exact record.

The [iPhone 11 and 12 checks](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/50165145838),
[additional 27 restore images](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/50165527635)
and the two earlier firmware investigations below cover all 31 images.
Each device record contains the original MVNO and Wholesale 74.5.1 files.
For every record, both common signatures and every supplied override signature
verified with the independently identified Apple key. Counting the shared files
once per model gives **146 signature groups** across the 70 bundles.
The pack also preserves the previous seven exact device/build combinations.

| Verified file | SHA-256 |
| --- | --- |
| [Built-in carrier collection](bundled.carrierpack) | `ba0084366c00c03f919154b17cc2d334418dcb12f2dc00f6c112f1792fb6f596` |
| [LightSpeedSwap 0.7.6](dist/LightSpeedSwap.pyz) | `9c3471e5fe26bed8d9b651535659f9d14f4057845b264c2527b22e822ba52938` |

[Offline tests](test_24d5036h_devices.py) check selection without firmware
tools or a network request and compare each generated IPCC with its original
Apple files. The 35 models describe **firmware coverage**. The device reports
below remain the evidence for activation, restarts and cellular behavior.

## Previously unseen developer firmware

The [iPhone SE firmware trial](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/50170506434/job/154716969082)
used a pre-release build with the built-in developer approvals withheld.
It downloaded the Apple restore image, checked the decrypted OS digest
and verified both signed bundles. Offline packaging reproduced the original
carrier files. This test did not install anything on a phone.

On iPhone 11 and iPhone 12 images, SHA-384 of the decrypted DMG matched
the manifest's OS digest. The encrypted AEA had a different digest.
The CLI verifies the decrypted image before reading a new developer pair.
It requires an exact developer install identity, a trusted OS component,
matching board overrides, acceptable carrier versions and one valid Apple
signer across both targets. It never extracts a trusted public key from a pack.

[Simulated downloads](test_dynamic_firmware.py) use genuine signed Apple carrier
bytes with synthetic OS data and an unlisted product or build. They cover
a changed OS digest, unsupported board, conflicting identities, mixed signers,
an altered inventory, offline reuse, transfer to another computer, and loss of
the local verification key. A local HMAC receipt binds the normalized device
identity, original manifest and both complete carrier inventories. A computer
with a different state directory must verify an unfamiliar developer pair
from Apple itself. Signature verification still runs on every cache read.

# iPhone 17 Pro Max test build for [issue #5](https://github.com/ThomasPServo/LightSpeedSwap/issues/5)

**iPhone18,2 / V54AP / iOS 27.4 beta / 24D5036h**

The [firmware test](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/50098976351/job/154465190470)
checked the complete [Apple restore image](https://updates.cdn-apple.com/2026WinterSeed/4d8cc9f4-3115-429b-a105-5f1b6bbeb7d7/iPhone18,2_27.4_24D5036h_Restore.ipsw)
and extracted `143-26123-015.dmg.aea`. Version 0.7.5 rejected both MVNO
signature groups, reproducing the report. Both original 74.5.1 bundles
verify under the same independently identified Apple development key
documented below. Both `common` and `V53_V54_V57` passed for each bundle.
The rebuilt CLI rejected a one-byte change to each of the 13 carrier files
in turn and preserved the original cache. The two reports used different manifests and carrier file hashes.

| Input | SHA-256 |
| --- | --- |
| Apple IPSW | `6e42e37f57053595a4065e6b554e28773481976967e2ea7231999b630df26d1f` |
| BuildManifest.plist | `8f7d75c0aee1a64e89a3f1d23ea499139c1c367b13ca5d572db04d673aac1dc2` |
| Complete carrier pair | `286693ca589709e1a0ea78a1a16df355040d790567dc46b8cee3e199e94a6eb8` |
| [V54AP carrier pack](packs/24D5036h/LightSpeedSwap-iPhone18-2-v54ap-27.4-24D5036h.carrierpack) | `4f7df05d0c7dd1d49e5c1efa0aec698769e6fc24073e5af2782f3d769618b71a` |

The regression tests use synthetic SIM data. They check selection of Wholesale
74.0 on `kTwo` while Verizon 74.6 occupies `kOne`, reject swapped manifests
and carrier files, and require the original ICCID after a simulated restart.
To repeat the firmware check, run `python diagnose_24d5036h.py --board v54ap --firmware DIR`
with an empty working directory and at least 25 GiB free. No physical iPhone
17 Pro Max installation or cellular service test has been confirmed.

# 0.7.5 fixes [issue #4](https://github.com/ThomasPServo/LightSpeedSwap/issues/4)

**iPhone 18 Pro Max · iPhone19,3 / V64AP / iOS 27.4 beta / 24D5036h**

The [reporter confirmed](https://github.com/ThomasPServo/LightSpeedSwap/issues/4#issuecomment-7777600608) that the test build prepared both
74.5.1 bundles from a fresh firmware download on macOS. The active line
started on Wholesale 74.0. After one install and restart, the CLI verified
Wholesale on the same SIM at or above the prepared version. The final log
does not print the exact active version. This confirms a Wholesale refresh.
It leaves MVNO switching and voice, data and IMS on this build unconfirmed.

The [stock macOS reproduction](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/49710504198/job/153129649511)
found that both 74.5.1 bundles failed the production key on all six groups
and four standalone PRI signatures. Native XML matched Python. All the same
checks passed on 24C5049f.

The [independent SystemOS comparison](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/49714301724/job/153142169770)
read the named P-384 public keys from Apple's CarrierBundleUtilities in
the 24B119 release and 24D5036h beta. Both images contain the same production
and development keys. The production key matches the existing pin. The SHA-256
of the uncompressed development point is
`cabad8c29d33a260b175daf1472652e93674bdfdbe2ec24e2278cf35044cf485`.

LightSpeedSwap selects the development key only when all four device fields,
the exact BuildManifest SHA-256 and the hash of both complete file inventories
match the Apple download. The inventory is a sorted compact JSON map from target
to relative filename to lowercase SHA-256 of the original file bytes. It includes
the signatures. Each signature group must still pass under the selected key.
No pack label, supplied key or beta version string enables a new signer.
Other inputs and standalone carrier updates still require production signatures.

The [macOS verification run](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/49714826459/job/153143881320)
verified all six signature groups, imported the pair with the test CLI
and checked both generated IPCCs against the original files. The release
test imports the [same carrier pack](packs/24D5036h/LightSpeedSwap-iPhone19-3-v64ap-27.4-24D5036h.carrierpack) and checks both status actions
for an active Wholesale 74.0 line. Production-only standalone checks
continue to reject these development signatures.

| File | SHA-256 |
| --- | --- |
| BuildManifest.plist | `336af2ba0d0d5329f3f24488edfd2f967c9021a17cd7a5bfc24b16b7d7616e2a` |
| 72,049-byte carrier pack | `77eba745e2aadcb261d2e21fb56b91ac5464aedbc34e9cafb28247581138d1cb` |

# 0.7.4 update lifecycle and beta matrix

The local suite passes all **179 tests** on Linux/Python 3.12. `pip check`,
`doctor` (all seven included original signed entries), CLI execution, and
reproducible distribution checks pass. The update tests cover older pack imports,
refreshes over newer carrier-only updates, updates arriving during downloads,
writer-lock enforcement, included/cache selection after app updates, conflicting
pair recovery, per-target version progression, minimum-iOS checks at
save/read/import, and status reporting without an online freshness claim.
Synthetic future bundle versions use an isolated test signing key only inside
tests; the production Apple trust anchor is unchanged. These tests establish
update policy and parsing, not compatibility with unreleased iOS behavior.

On 2026-11-04, a saved live AppleDB/IPSW.me snapshot enumerated **35 iPhone
identifiers, 16 iOS 27 beta/RC builds, and 488 model/board/build combinations**.
The current lookup and manifest code was replayed against that snapshot:

| Scope | Passed | Unavailable / failed |
| --- | ---: | ---: |
| Beta combinations (13 builds) | 419 | 0 |
| RC combinations (3 builds) | 65 | 4 unavailable IPSWs |
| Unique actual Apple IPSW manifests | 442 | 0 |
| Sidecar/archive manifest SHA-256 comparisons | 442 | 0 |
| Negative identity/format controls | 2,904 expected rejections | 0 unexpected acceptances |

Unavailable combinations: iPhone19,2/V63AP, iPhone19,3/V64AP and
iPhone19,7/V64sAP on 27.0 RC/24A435; iPhone19,4/V68AP on 27.2 RC/24B91016.
Neither index supplies a unique active exact-build IPSW for these combinations.
There were no index-fetch errors or missing board metadata. The matrix exits
nonzero when any combination is unavailable; these four are not counted as passes.
All 442 manifests were fetched through the production ZIP range reader and
validated against their exact product, board, numeric version, and build.

To audit a newly fetched catalog, choose an empty output directory:

```sh
python beta_firmware_matrix.py --output /path/to/new-audit --archive-checks all
python check_beta_manifest_rejections.py --output /path/to/new-audit
```

Use `--reuse-snapshot` to replay an existing audit instead of fetching fresh
indexes. Reports include source-file SHA-256 values and explicitly distinguish
cached evidence, actual archive reads, metadata gaps, and lookup failures.
This matrix reads manifests only; it does not download hundreds of multi-GB
filesystems, verify their carrier signatures, or access physical phones.

The original discovery-only PR revision c712793 passed all 18 compatibility
jobs in [run 41844217861](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/41844217861).
A duplicate run had one cancelled job; rerunning that job on the unchanged
revision completed successfully. New 0.7.4 code must pass its own workflow before
publication; the old run is not evidence for the later changes.

## iPhone 18 Pro Max on iOS 27.3 beta 2

On 2026-11-24, automatic lookup for `iPhone19,3 / V64AP / 27.3 / 24C5049f`
resolved the [Apple IPSW](https://updates.cdn-apple.com/2026FallSeed/e5812d44-e8b5-4cc1-bdc9-de4d7a309002/iPhone19,2,iPhone19,3,iPhone19,7_27.3_24C5049f_Restore.ipsw).
The production ZIP reader fetched the 3,339,028-byte BuildManifest directly from
that archive. Its SHA-256 is `9255e203651ff2551725103337be45418b38c99cb0dfedb9c3684d2cdc39c9da`.

| V64AP identity | Filesystem image |
| --- | --- |
| Developer Erase Install (IPSW) | `141-93738-042.dmg.aea` |
| Developer Upgrade Install (IPSW) | `141-93738-042.dmg.aea` |
| Recovery Customer Install | `141-93066-049.dmg.aea` |

The 0.7.3 release reproduces [issue #3](https://github.com/ThomasPServo/LightSpeedSwap/issues/3).
The 0.7.4 CLI selects the 9,797,894,144-byte Developer image. On Windows
Server 2025 x64, the native runner downloaded the image from Apple, decrypted
it, extracted both carrier bundles, verified their six signature groups and
exported the pack below. The manifest and all 19 carrier files matched a
separately archived copy byte for byte. The offline regression imports the
pack, validates both signed 74.0 bundles and rejects a Recovery-only manifest.
The run covered firmware preparation without a connected iPhone.
[Windows extraction and verification](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/45380428183/job/138397718918).

| Verified artifact | SHA-256 |
| --- | --- |
| Developer filesystem image | `2d0a8282bd15d068ad243b0220e8151103efbbe54bb6a903402446dcdfd12a51` |
| [198,958-byte carrier pack](packs/24C5049f/LightSpeedSwap-iPhone19-3-v64ap-27.3-24C5049f.carrierpack) | `e7fc6869562ade81020050224e1a7f40b79e4f32e4c66c381ff702f74eb6542b` |

## Intel Mac dependency

The Espressif wheel URL used by 0.7.1–0.7.3 returned a rebuilt file during
[the 0.7.4 compatibility run](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/41855277065).
On 2026-11-24 both of Espressif’s download hosts returned the same 3,716,685
bytes, with SHA-256 `734a541c8ad5642a4d0cb25c9da74559e4c2f73161cb2d1f016e63a91081e1e1`.
We verified every hashed entry in the wheel’s RECORD and compared all 110
Python files and type stubs with the hash-pinned PyPI 50.0.2 source archive.
The x86_64 native extension links to libSystem and libiconv in /usr/lib.
The 0.7.4 requirements bind pip to these bytes at a specific Git commit.
The original cp311-abi3 wheel tag retains its macOS 10.12 deployment target.
[Espressif wheel index](https://dl.espressif.com/pypi/cryptography/).

## Unreleased beta firmware discovery and manifest handling

On 2026-11-04, live IPSW.me lookup had no exact entry for iPhone18,2 / iOS 27.3 /
24C5037i. The new AppleDB fallback resolved the HTTPS Apple IPSW below, filtering
the HTTP mirror that AppleDB adds to its published API:

https://updates.cdn-apple.com/2026FallSeed/7b4dad3a-c3aa-4e0f-9e1b-911d7b53867f/iPhone18,2_27.3_24C5037i_Restore.ipsw

The existing bounded range reader retrieved `BuildManifest.plist` directly from
that Apple archive (817,084 bytes; SHA-256
`4920ce46a3239ea291ab065d5ad5c41b2e4ff08f5c9391e85aaf578c080d8f89`).
It declares ProductVersion `27.3`, ProductBuildVersion `24C5037i`, and
SupportedProductTypes `[iPhone18,2]`. The V54AP identities contain Developer
Erase/Upgrade IPSW variants and a separate Recovery Customer Install variant.
The new validator selects the unique OS image `141-93003-026.dmg.aea` from the
Developer identities; the previous Customer-only validator cannot select it.

All 156 offline tests passed on Linux / Python 3.12. Coverage includes exact
product/build/version/board matching, beta/RC display labels, HTTP mirror
exclusion, index outages, ambiguity, invalid metadata, and failure before cache
creation. A separate test signs every payload group with a generated non-Apple
P-384 key and confirms those internally consistent signatures are rejected.
`doctor` verifies all seven included entries, `pip check` passes, and the rebuilt
CLI reports its version. Cross-platform CI remains the responsibility of the
PR/release workflow.

This validates discovery and the actual Apple manifest, not the beta carrier
payloads or physical switching. No full filesystem image was downloaded and no
phone was accessed. Unknown beta signing keys still fail closed. The production
Apple trust anchor and signature verifier are unchanged; a key derived from the
untrusted signatures themselves must not be accepted as an Apple trust anchor.
Full beta signing support requires an independently verified Apple key and
actual carrier payload validation. This discovery test did not modify the published v0.7.3 asset.

## 0.7.3 slow-download and resume regression coverage

All 139 local offline tests passed on the development Linux/Python 3.12 host.
The release workflow runs the full macOS/Windows/Linux compatibility matrix.

Deterministic HTTP-range fixtures simulate more than 45 minutes of successful
transfer, socket resets/timeouts, temporary server failures, and exhausted
retries. Stored and deflated ZIP64 image members are interrupted, reopened with
a fresh reader, and completed without HTTP requests for the saved prefix. Tests
check complete SHA-256/CRC receipts, corrupted-checkpoint rejection/removal,
changed-image replacement, writer/clear locking, and bounded range memory.

A preparation pipeline test interrupts a real ZIP fixture, verifies that only
the compressed checkpoint survives cleanup, then resumes through preparation
and the actual signed-bundle cache checks. Successful preparation removes the
checkpoint and expanded images. TLS failures and invalid range responses are
not retried insecurely. No test accesses or writes to a phone. The Windows
report on iPhone16,1 / 27.0.1 / 24A446 is a download failure report, not a successful
extraction or activation result for that exact firmware.

## 0.7.2 HTTPS certificate regression coverage

The download paths now add explicit certifi roots to Python's default/configured
trust. Offline tests perform real TLS handshakes in memory: a missing default CA
store is repaired, explicit configured roots remain trusted, and unknown issuers
and incorrect hostnames are rejected. Metadata and range request tests check
that the verified context reaches urllib. There is no insecure retry.

Intel setup CI additionally requests the IPSW.me device index and an Apple HTTPS
resource with default CA file/directory paths missing. This checks HTTPS trust
without accessing a phone or downloading a firmware image. See the release
workflow for results on each host; local TLS fixtures do not establish remote
service availability or physical device activation.

# Validation for 0.7.1

The repository and universal CLI contain the carrier-switching functionality,
its firmware preparation and signature checks, SIM hygiene, and related diagnostics.
The separate radio dashboard, native reader, and radio research have been removed.
The 0.7.0 carrier-switching suite contained 125 offline tests. No physical phone was
connected to the automated test hosts. Its 12 configurations in the
[GitHub compatibility run](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/41316884588)
passed on macOS, Windows, and Linux with Python 3.11–3.14.

## Intel Mac setup in 0.7.1

The dependency resolver selects a single, SHA-256-pinned Espressif wheel only
for a Darwin/x86_64 interpreter. It remains cryptography **50.0.2**; other hosts
use the existing PyPI pin. pip checks the URL hash before installing and is
instructed not to build cryptography from source. A failed 0.7.0 dependency
installation can be repaired by running the new app's `setup` command again.
The installer keeps the existing compatible private interpreter and does not
remove the carrier cache or baseline receipts.

- Vendor: [Espressif's maintained Intel build](https://github.com/espressif/idf-python-wheels#macos-intel-x86_64-and-cryptography).
- File: `cryptography-50.0.2-cp311-abi3-macosx_10_12_x86_64.whl`.
- Bytes: 3,716,685.
- SHA-256: `40d870c49cc78ea7f3db421e7a1ae2bd12d9548157714de729c3b7cccd469af0`.
- All 110 `.py`/`.pyi` files match the official PyPI 50.0.2 source distribution.
- PyPI source SHA-256: `7b46165bb56eb4704e2eaaf86f3c940d19154535d9b0ca7d6d590b04060e00d5`.

This is a third-party build of the current dependency, not renewed Intel support
from PyCA. The hash pins reviewed bytes; it is not a claim that the native
binary was reproduced bit for bit. Intel native imports, Apple's bundled
signature checks, and external library linkage are checked in our own CI.
The `.pyz` remains under 500 KiB because the wheel is downloaded at setup time.

The expanded workflow has 16 Python 3.11–3.14 jobs across Linux, Windows, Apple
Silicon macOS, and Intel macOS 15, plus two actual zipapp setup jobs on Intel
macOS 15 and 26/Python 3.14. Setup tests begin with an incomplete environment,
disable access to compilers and OpenSSL development files, run setup twice,
and compare the original receipts/cache afterward. Publication is gated on all
18 jobs. The run evidence is recorded below when validation completes.

## Physical SA and UC confirmation

On 2026-11-01, the project owner confirmed that **5G Standalone (SA) and the
5G UC indicator were tested and are working on an iPhone 18 Pro, US model**,
with US Mobile Light Speed. This is a positive physical-device report, separate
from the offline tests and firmware configuration inspection below.

The earlier session also confirmed switching in both directions on
`iPhone19,2 / V63AP / iOS 27.2 / 24B119`, with a reboot needed. The new SA/UC
report does not separately specify its CLI revision, firmware build, or radio
test procedure, and no modem trace was supplied for independent analysis.
It establishes a known-working owner-reported result, not all-model coverage,
a measured priority/speed change, or validation of eSIM replacement and legacy
migration. The CLI itself checks the active bundle; it does not measure SA,
connected bands, QCI, or 5QI.

## Local Windows and Linux preparation

`setup-device` and the standalone pack builder use pinned native `ipsw` 3.1.741
for AEA decryption and 7-Zip 26.05 for direct APFS reading on Windows/Linux.
No filesystem mount, FUSE/kernel driver, WSL, or Mac is involved in this path.
The helper archives and individual binaries/DLLs are SHA-256 pinned. Windows'
official 7-Zip package is unpacked as data; its installer is never executed.

The [native firmware run](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/41316598947)
at `0c45a83afdc69b1a4a6b6ffee373644700233306` fetched the actual **iPhone19,2 /
V63AP / iOS 27.2 / 24B119** filesystem from Apple. Each successful job checked
the download CRC, AEA decryption, APFS extraction, all six signature groups,
original-byte comparison, and image cleanup:

| Host | Fresh firmware preparation |
| --- | --- |
| Ubuntu 24.04, x86-64 | [Passed](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/41316598947/job/124877850490) |
| Ubuntu 24.04, ARM64 | [Passed](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/41316598947/job/124877850246) |
| Windows Server 2025, x64 | [Passed](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/41316598947/job/124877850386) |
| Windows 11, ARM64 | [Passed](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/41316884511/job/124878703073) |

Windows ARM was verified separately at
`793649ba8c6accbd3c233a7b3e59c220f1ba23a1`, which adds a bounded retry when
Windows briefly locks the temporary unpacker after it exits. That job started
with native ARM64 Python, ran the app's managed x64-runtime bootstrap, passed
all 125 tests in that runtime, then used the native ARM64 `ipsw` and 7-Zip
helpers for actual firmware preparation. No older cryptography package was used.

All four generated artifacts were also downloaded independently. Their GitHub
artifact digests and internal checksums verified, all six Apple signature groups
verified again, and each complete decoded pack matched the earlier macOS artifact.
The ZIP digests differ because the archive headers include preparation timestamps;
the manifests and original carrier bytes are identical. Each pack is 198,566 bytes.
The downloaded filesystem SHA-256 was
`7d9e3aa60fc241567578ffd66e4c741b91b8a1aa916ca8b17232279a5ab4b143`.
These tests establish host preparation for this actual image; no Windows/Linux
phone was connected and no claim of physical USB activation is made.

Independently checked artifact ZIP SHA-256 values (artifacts expire after seven days):

| Host | Artifact SHA-256 |
| --- | --- |
| Linux x86-64 | `3b2ab85747676b948910180e5c9e3dad695a8795d55cf7ad70e1becff7aab58e` |
| Linux ARM64 | `58648648f6b6e8598332534a438ce6602308cbf706fe9fb22bcb0a0be5155b00` |
| Windows x64 | `ae78861e97dc381257ff0508a0bab8a12d5391231873ff61ec6f7b8ecafd92ee` |
| Windows ARM64 | `9ba16776ae490a9886117fc149b40557a693ebce8179ec1f822422047fe705e2` |

Native-reader regression tests cover APFS POSIX modes, alternate attributes,
path traversal, links, other carriers, ambiguous volumes, duplicate/oversized
members, exact output inventories, original signed bytes, helper tampering,
process time/output limits, and bounded Windows executable cleanup. Two runtime
tests cover choosing x64 Python on Windows ARM because the pinned cryptography
version does not publish an ARM64 wheel. Unknown image/metadata formats stop
preparation before a phone write.

## GitHub firmware preparation

`Prepare carrier pack` runs the standalone builder on a selected GitHub-hosted
macOS, Windows, or Linux runner,
fetching the selected Apple image and exporting both verified bundles. Its nine
offline tests cover strict public-only inputs, fresh downloads despite an included
payload, wrong-firmware rejection before image download, corrupted signatures,
mismatched pairs, safe output handling, mount-failure retention, checksums, and
round-trip import through the existing CLI payload code. Large images are mocked
in those tests; the carrier files and signature verification are real.

The separate [live preparation run](https://github.com/ThomasPServo/LightSpeedSwap/actions/runs/41283236191)
at commit `696ca6d4010d2a92f78c83ed6e02ef229ce34d75` completed successfully on
2026-11-01 for **iPhone19,2 / V63AP / iOS 27.2 / 24B119**. It took about 19 minutes
on a GitHub-hosted macOS 26 ARM64 runner. This was a fresh Apple download, AEA
decryption, read-only filesystem mount/extraction, signature check, successful
unmount, and image cleanup. The runner already had 95.9 GiB free, so its space
check did not need to remove Xcode.

- Filesystem: `141-68953-104.dmg.aea`, 9,529,458,688 bytes, CRC32 `20fba432`.
- Filesystem SHA-256: `7d9e3aa60fc241567578ffd66e4c741b91b8a1aa916ca8b17232279a5ab4b143`.
- Pack: `LightSpeedSwap-iPhone19-2-v63ap-27.2-24B119.carrierpack`, 198,566 bytes.
- Pack SHA-256: `767395064472875b66f191ea8c2cc74bc12fd4017fa0cdfb5434a9c9d834cfad`.
- Artifact ZIP: 202,637 bytes; SHA-256
  `e86a2424f692ceeaa6f6fa78cf9b6874c868b7582a198aee0ea57b005d7fbe65`.

The artifact was downloaded independently and checked against GitHub's artifact
digest and its internal checksums. It contained exactly the pack, provenance,
and checksum files. Both carrier bundles are version 73.0, all six signature
groups verified again, and their file bytes matched the previously verified
included files. Import through the existing payload code succeeded on Linux
without a phone. The image hash also matched the earlier independent download.

This establishes preparation and host import for that identity, not new physical
activation evidence or automatic support for unknown future firmware formats.
Generated artifacts expire after 14 days; no full image was uploaded or committed.

## Actual firmware coverage

| Product / board | iOS / build | Carrier version | Evidence |
| --- | --- | --- | --- |
| iPhone19,2 / V63AP | 27.2 / 24B119 | 73.0 | Original signed payloads; user previously confirmed both directions with reboot |
| iPhone19,3 / V64AP | 27.2 / 24B119 | 73.0 | Original signed payloads; offline only |
| iPhone19,7 / V64sAP | 27.2 / 24B119 | 73.0 | Original signed payloads; offline only |
| iPhone12,1 / N104AP | 27.2 / 24B119 | 73.0 | Actual separate Apple image; offline only |
| iPhone13,2 / D53GAP | 27.0 / 24A437 | 72.0 | Previously unfamiliar image, imported and tested in this release |
| iPhone13,3 / D53PAP | 27.0 / 24A437 | 72.0 | Same unfamiliar image, separate manifest/board identity verified |
| iPhone19,4 / V68AP | 27.2 / 24B91020 | 73.0 | Previously unfamiliar separate-device build, imported and tested in this release |

The unfamiliar identities were first confirmed absent from the old bundled
pack. Their filesystem members were obtained from Apple, complete ZIP member
CRC32 checked, AEA-decrypted, and read as APFS. Both original carrier bundles
passed all Apple P-384 signature groups, board applicability, cache import,
and byte-preserving IPCC construction. No signed payload edits were required.
Full public BuildManifest bytes and official source URLs are retained in the
small content-addressed carrier pack; no complete firmware image is shipped.

Unfamiliar-image receipts:

| Build | Filesystem member | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| 24A437 | `043-69280-657.dmg.aea` | 8,321,499,136 | `3e4720f0be6652923a166aa93c8e202d61ad4865089e4239f5a6527ecfed490d` |
| 24B91020 | `141-28898-095.dmg.aea` | 9,529,458,688 | `d78cb6f8a4d9148d580c24572a5a2a5ecab2c0fc96ac1ff7bb146908f9fc02fb` |

Both manifests were also independently fetched through the new bounded Python
range reader and matched the previously extracted manifest bytes exactly.
The external extractor was killed during large downloads; a bounded research
resume helper completed those images and checked their full CRCs. The app now
uses its own sequential bounded range reader for ZIP members. This is not a
claim that the entire automatic macOS pipeline was executed on this Linux host.

## Regression coverage

- Original bytes/signatures, both directions, board groups, exact-build routing,
  ambiguous Recovery/normal images, wrong firmware and tampered files.
- Deduplication, entry/byte caps, eviction, atomic writes, invalid schemas,
  duplicate index keys, oversized data, missing objects and archive paths.
- Stored/deflated ZIP64 streaming, full-response rejection, exact range/length,
  archive-size changes, CRC failures and actual-member disk budgets.
- Reproducible CLI builds, execution, private-state paths, archive extraction
  validation, no automatic dependency install or phone access before setup.
- One install/reboot, bounded timeouts, same-SIM/build verification, incomplete
  metadata, manual reboot, explicit errors, and uncooperative async cleanup.
- Full-SIM selector isolation, no plaintext identifiers in restoration receipts,
  original-baseline preservation, replacement-device/SIM receipt isolation,
  software-change reporting and switch/revert integration with a fake phone.
- Newer active carrier version rejection, signed update-pair import, preservation
  of old cache on rejected downgrade, refresh with unchanged bundle identifier,
  and rejection of stale post-install version observations.
- Regular T-Mobile, AT&T and Verizon selected-line rejection in both directions;
  secondary-line identity isolation; ambiguous legacy migration rejection.

Synthetic iOS 28/30 labels test parser compatibility only. Unknown variants,
signature generations/keys, and cache formats stop before device installation.
They do not establish support for unreleased firmware behavior.

## SIM hygiene firmware check

The original 24B119 CommCenter parser/scoring excerpts were executed in Unicorn
with synthetic full-SIM selectors. Its SHA-256 was
`0a8eead80d5678c496c83cf987b913eacea856070f55ad7fdb69339e982d6c65`.
The matching synthetic SIM scored 88.0. Changing the ICCID's last digit while
keeping old prefixes scored 0.0; changing the IMSI's last digit scored 0.0;
empty IMSI/ICCID scored 0.0. External CoreFoundation/libc calls were modeled,
with the corrected empty-string rule. This is not whole-iOS emulation or a
physical eSIM removal test. The native comparator remains prefix-based.

The actual 24B91020 `mobile_installation_proxy` binary exposes the carrier
install route and `CTServerConnectionInstallCarrierBundle`. Its uninstall
route is an application-uninstall route. No validated paired-USB carrier
uninstall API was established. The app therefore does not pretend that a
receipt, full-SIM selector, migration, or `revert` deletes all carrier files or
restores exact pre-run filesystem state. It cannot refresh an override while
closed/disconnected. Automatic carrier OTA precedence is not guaranteed.

The earlier bidirectional-switch report applies to the prefix-selector release.
The later SA/UC confirmation is recorded above without assuming a CLI revision.
Physical tests of the narrowed selector's isolation, migration, eSIM replacement,
automated reboot, and cross-carrier service remain separate coverage gaps.
The firmware runs above establish extraction on their listed
hosts for the requested identity; they do not test every future image or phone.

## Dependencies and sources

Top-level versions: pymobiledevice3 11.49.1 and cryptography 50.0.2. Runtime setup
uses a private environment. Optional blacktop/ipsw 3.1.741 and 7-Zip 26.05
helpers have pinned archive, executable, DLL, and (for 7-Zip) license hashes in
`carrier_payloads.py` and `carrier_native.py`.

- [IPSW extraction implementation](https://github.com/blacktop/ipsw/blob/v3.1.741/internal/commands/extract/extract.go)
- [AEA implementation](https://github.com/blacktop/ipsw/tree/v3.1.741/pkg/aea)
- [IPSW release](https://github.com/blacktop/ipsw/releases/tag/v3.1.741)
- [7-Zip APFS reader](https://github.com/ip7z/7zip/blob/26.05/CPP/7zip/Archive/ApfsHandler.cpp)
- [7-Zip release](https://github.com/ip7z/7zip/releases/tag/26.05)
- [pymobiledevice3 installation service](https://github.com/doronz88/pymobiledevice3/blob/master/pymobiledevice3/services/installation_proxy.py)
- [Unfamiliar 24A437 Apple image](https://updates.cdn-apple.com/2026FallFCS/f35a2940-4b73-46b3-8ac7-01296d8a033b/iPhone13,2,iPhone13,3_27.0_24A437_Restore.ipsw)
- [Unfamiliar 24B91020 Apple image](https://updates.cdn-apple.com/2026FallFCS/8d0335dc-f553-4d16-b07b-28951fde8f9e/iPhone19,4_27.2_24B91020_Restore.ipsw)
