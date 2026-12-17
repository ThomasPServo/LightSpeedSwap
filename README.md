<p align="center">
  <img src="assets/lightspeedswap-logo.png" alt="LightSpeedSwap" width="620">
</p>

# LightSpeedSwap


**Important note: You can switch the same eSIM back to MVNO without replacing it. What I should’ve made clearer is that revert leaves LightSpeedSwap’s SIM-specific matching rule on the phone. Even after you switch back, iOS may keep using the older settings installed by LightSpeedSwap when Apple ships a newer carrier bundle. I’ve tested switching to Wholesale and back on my iPhone. I haven’t verified which bundle wins on a real phone after an iOS or carrier settings update. If you use LightSpeedSwap, be prepared to refresh the bundle manually. After an update, run status and check both the bundle name and its version. Seeing “MVNO” or “Wholesale” alone won’t tell you whether you’re up to date.**

A compact Python CLI for switching **TMobile_MVNO_US ↔ TMobile_Wholesale_US**
on an eligible iPhone running **iOS 27 or later**. It detects the active bundle,
uses original Apple-signed files for the exact firmware, installs once, restarts
once, and verifies the selected SIM afterward.

For **US Mobile Light Speed**, the Wholesale bundle enables the carrier settings
used for **5G Standalone (SA)** and the **5G UC indicator**. **SA and UC have been
tested and confirmed working by the project owner on an iPhone 18 Pro, US model.**
This is a known-working device report; other models, firmware, SIM provisioning,
and coverage can produce different results. A UC icon alone does not prove SA
or a change in network priority. See [the test evidence](VALIDATION.md#physical-sa-and-uc-confirmation).

**No backup, restore, OS downgrade, or Find My change.** `--skip-backup` remains
accepted for compatibility; every command always skips backups.

CarrierSIM reports its AirTraffic method blocked beginning with iOS 27.2 beta 3
(24B5099f). LightSpeedSwap uses a separate paired IPCC installation route with
the original signed carrier files. It does not modify the signed settings.

## Download and run

Download [LightSpeedSwap.pyz from the latest release](https://github.com/ThomasPServo/LightSpeedSwap/releases/latest/download/LightSpeedSwap.pyz)
and its [SHA256SUMS.txt](https://github.com/ThomasPServo/LightSpeedSwap/releases/latest/download/SHA256SUMS.txt).
The [release page](https://github.com/ThomasPServo/LightSpeedSwap/releases/latest)
includes the release notes and source archives.
This is a universal **Python zipapp**, not a native standalone executable.
Python 3.9+ starts it; explicit one-time setup prepares a private Python 3.11+
runtime with the tested dependencies. Python and dependencies are not embedded
in the small app download.

**iPhone 17 Pro Max test build for [issue #5](https://github.com/ThomasPServo/LightSpeedSwap/issues/5).**
For `iPhone18,2 / V54AP / 27.4 / 24D5036h`, choose **Download raw file** for
[the test CLI](dist/LightSpeedSwap.pyz), its [test checksum](dist/SHA256SUMS.txt)
and the [V54AP carrier pack](packs/24D5036h/LightSpeedSwap-iPhone18-2-v54ap-27.4-24D5036h.carrierpack).
Save the files in the same folder. The published 0.7.5 CLI cannot verify this pack. Keep your existing cache and receipts.
Run `status` first to identify your line. In the report, Verizon is on `kOne`
and Wholesale is on `kTwo`. Substitute your own T-Mobile slot if it differs.

```sh
python3 LightSpeedSwap.pyz setup
python3 LightSpeedSwap.pyz status
python3 LightSpeedSwap.pyz setup-device --slot kTwo --bundle-pack LightSpeedSwap-iPhone18-2-v54ap-27.4-24D5036h.carrierpack
python3 LightSpeedSwap.pyz status --slot kTwo
```

These commands prepare the files without installing them. On Wholesale 74.0,
look for `refresh_available` with prepared version 74.5.1. The unselected
dual-SIM view may show no SIM identifiers. Check the selected line before
attempting a refresh. Physical activation on this model remains unconfirmed.

**0.7.5 fixes [issue #4](https://github.com/ThomasPServo/LightSpeedSwap/issues/4) on iPhone 18 Pro Max running iOS 27.4 beta (24D5036h).**
Replace the old `.pyz` and run `setup`, then `setup-device` and `status`. Keep
the state folder to preserve your cache and restoration receipts.

If `status` shows **iPhone19,3 / V64AP / 27.4 / 24D5036h**, you can skip the
large firmware download. Save the [72 KB carrier pack](https://raw.githubusercontent.com/ThomasPServo/LightSpeedSwap/v0.7.5/packs/24D5036h/LightSpeedSwap-iPhone19-3-v64ap-27.4-24D5036h.carrierpack)
in the same folder as the CLI and run the following commands. Windows users
can substitute `py -3` for `python3`.

```sh
python3 LightSpeedSwap.pyz setup
python3 LightSpeedSwap.pyz setup-device --bundle-pack LightSpeedSwap-iPhone19-3-v64ap-27.4-24D5036h.carrierpack
python3 LightSpeedSwap.pyz status
```

Both prepared bundles should show 74.5.1. Preparation leaves the phone unchanged.
If you already installed Wholesale with the issue #4 test build, check its
active version before attempting another install.

**iPhone 18 Pro Max on iOS 27.3 beta 2 (24C5049f).** If `status` shows
`iPhone19,3 / V64AP` and this build, download the
[199 KB carrier pack](https://raw.githubusercontent.com/ThomasPServo/LightSpeedSwap/v0.7.4/packs/24C5049f/LightSpeedSwap-iPhone19-3-v64ap-27.3-24C5049f.carrierpack).
It contains both original Apple-signed 74.0 bundles extracted on Windows.
With the pack and the current CLI in the same folder, Windows users can run:

```powershell
py -3 LightSpeedSwap.pyz setup
py -3 LightSpeedSwap.pyz setup-device --bundle-pack LightSpeedSwap-iPhone19-3-v64ap-27.3-24C5049f.carrierpack
py -3 LightSpeedSwap.pyz status
```

This skips the 9.125 GiB image download. For other models or builds, run
`setup-device` to prepare their exact firmware.

**Intel Mac setup in 0.7.4** uses a snapshot of Espressif’s Intel build of
**cryptography 50.0.2**. Earlier downloads can stop at a checksum mismatch
because the vendor rebuilt the wheel under the same filename. Download the
new CLI and run `python3 LightSpeedSwap.pyz setup` again. Setup checks the
snapshot’s SHA-256 and keeps the existing carrier cache and restoration receipts.
Only Intel Mac setup downloads the wheel. OpenSSL is included in the wheel.
[Build and verification details](VALIDATION.md#intel-mac-dependency).

**0.7.2 fixes macOS certificate errors during `setup-device`.** Replace the
previous download and run `python3 LightSpeedSwap.pyz setup` once, then retry
`setup-device`. Firmware-index, Apple range, and helper downloads now load an
explicit certifi CA bundle alongside Python's configured trust roots. Certificate
and hostname checks stay enabled; no system certificate installation is needed.
The OpenSSL legacy-provider warning is separate from HTTPS certificate trust.

On macOS/Linux:

```sh
python3 LightSpeedSwap.pyz setup
python3 LightSpeedSwap.pyz status
python3 LightSpeedSwap.pyz setup-device
python3 LightSpeedSwap.pyz switch --to wholesale
python3 LightSpeedSwap.pyz switch --to mvno
```

On Windows (PowerShell or Command Prompt):

```powershell
py -3 LightSpeedSwap.pyz setup
py -3 LightSpeedSwap.pyz status
py -3 LightSpeedSwap.pyz setup-device
py -3 LightSpeedSwap.pyz switch --to wholesale
py -3 LightSpeedSwap.pyz switch --to mvno
```

**Firmware preparation runs locally on macOS, Windows, and Linux.** Windows
needs Apple's device drivers/services (installed with Apple Devices); Linux
needs working usbmuxd and permission to access its socket. These USB prerequisites
are separate from firmware extraction. USB behavior is not established by
offline tests or by successfully preparing a carrier pack.

| Host | Firmware preparation |
| --- | --- |
| macOS, Apple Silicon or Intel | Read-only APFS mount using `hdiutil` |
| Windows, x64 | Direct APFS reading with pinned `ipsw` and 7-Zip helpers |
| Windows 11, ARM64 | Same reader; setup selects x64 Python for dependency compatibility |
| Linux, x86-64 or ARM64 | Direct APFS reading with pinned native helpers |

Windows/Linux extraction needs no Mac, WSL, virtual machine, filesystem driver,
FUSE mount, or administrator/root access. On Windows ARM, the private Python
runtime uses Windows' x64 emulation because the pinned cryptography release has
no ARM64 wheel. The setup bootstrap handles this without downgrading dependencies.

Unlock and trust the connected iPhone. Unlock it again after the restart.
`--no-reboot` leaves the restart to you and reports it as pending. If the target
bundle is already reported active, nothing is installed; use `--reinstall` only
when you explicitly want another installation.

From source, use `python3 launcher.py setup` and `python3 launcher.py status`.
The existing `bash Setup.command` and `bash Run.command ...` launchers also work.

## Exact firmware without a growing collection of files

There is no fixed phone-model or firmware-build allowlist. `setup-device` checks
the connected product, hardware board, iOS version, and build, then retrieves
that exact firmware's carrier pair. Automatic lookup tries IPSW.me first, then
the exact-build [AppleDB record](https://github.com/littlebyteorg/appledb/blob/main/API.md)
when the first index is unavailable or has no match, including beta/RC builds.
Only one active Apple-hosted IPSW for the exact product/build is accepted;
OTA files, other models, and ambiguous matches are not substituted. If neither
index has the image, an explicit URL can still be supplied:

```sh
python3 LightSpeedSwap.pyz setup-device --firmware-url '<official Apple HTTPS IPSW URL>'
```

The manifest must match all four identity fields. Customer and Developer IPSW
erase/upgrade OS images are recognized; Research, Recovery, and unknown install
variants are not substituted.
Original carrier signatures and applicable board overrides must verify.
Signed files are never edited to make a package pass verification.

**Finding a beta IPSW does not establish full beta support.** Some beta carrier
bundles may use a signing key this version does not recognize. Those bundles
still stop at signature verification until an Apple key is independently
verified and supported. Deriving a key from the supplied bundle's signatures
does not prove Apple signed it. There is no signature-bypass option.

This build uses Apple's development key only for the two verified 24D5036h
pairs above. Each device identity must match its own manifest and complete
original file inventory. Other builds and standalone carrier updates require production
signatures. See [the verification record](VALIDATION.md) for details.

Prepared payloads occupy **one compressed, deduplicated cache**, capped at
**8 MiB and eight exact model/build entries**. An entry contains both directions.
The oldest prepared entries are evicted automatically when necessary. Oversized
new entries or failed writes leave the previous cache intact. Unknown cache
schemas stop with an explicit update requirement.

The included seven-model/build pack is 362,992 bytes: 39 unique objects replace
116 file references. The complete CLI is under 500 KiB.

```sh
python3 LightSpeedSwap.pyz cache info
python3 LightSpeedSwap.pyz cache clear
python3 LightSpeedSwap.pyz export-pack --output MyPhone.carrierpack
python3 LightSpeedSwap.pyz setup-device --bundle-pack MyPhone.carrierpack
```

Exported packs contain original signed files and public firmware metadata,
not SIM identifiers or a backup. Imports need no firmware download. Only import
packs you prepared or trust: carrier signatures authenticate the carrier bytes,
not an arbitrary pack author's firmware labels. Export never overwrites a file.

The `.pyz` stores its private runtime and cache under:

| Host | Default state directory |
| --- | --- |
| macOS | `~/Library/Application Support/LightSpeedSwap` |
| Linux | `$XDG_DATA_HOME/LightSpeedSwap`, or `~/.local/share/LightSpeedSwap` |
| Windows | `%LOCALAPPDATA%\LightSpeedSwap` |

`CARRIER_SELECTOR_HOME` can specify an absolute alternative. The source launcher
defaults to its source directory. Zipapp code is unpacked into a temporary folder
for each run and removed afterward; the runtime and bounded cache are shared
across app updates. A crashed cache writer can leave a lock; close app processes
before removing a stale lock reported by the app.

**Temporary space is different from retained cache size.** An unfamiliar firmware
requires several GB of download; reserve about 25 GiB or more. The app checks the
specific image's disk requirements and credits bytes already saved for resuming.
HTTP ranges stream only the selected IPSW member using bounded reads, not the
entire IPSW or sparse extraction from an encrypted APFS image.

**Slow downloads can continue beyond 45 minutes in 0.7.3.** Each request retains a
45-second socket inactivity timeout and up to three attempts for transient
connection errors or temporary server failures. Invalid ranges, certificate
failures, and non-Apple redirects are never bypassed. There is no total elapsed
download cutoff while the transfer keeps making progress.

If a connection fails or you interrupt `setup-device`, rerun that command to
resume. One unfinished compressed filesystem member and its small public source
receipt are kept under `.carrier-cache`, outside the 8 MiB verified-payload cap.
Both stored and deflated ZIP members resume without fetching the saved prefix
again. The saved bytes are reread/decompressed locally and the complete member
CRC is checked before decryption or extraction; original Apple carrier signatures
are still required before caching usable bundles. A changed URL, archive size,
or member metadata restarts that one pending download. Corrupt saved data is
rejected and discarded. To explicitly discard a pending download:

```sh
python3 LightSpeedSwap.pyz cache clear-download
```

This keeps verified bundles and restoration receipts. `cache clear` still clears
only prepared bundles. After a successful download the large checkpoint is
removed; after successful preparation the expanded images are removed as well.
Windows/Linux never mount the image. On macOS, uncertain unmount cleanup
preserves the backing image and reports its location. An older release that
already deleted a failed download cannot recover that earlier progress.

The optional firmware helpers are downloaded on demand into `.carrier-tools`
under the state directory. They use about 83–109 MiB, depending on the host:
`ipsw` 3.1.741 decrypts AEA, and Windows/Linux additionally use 7-Zip 26.05 to
read APFS. Archive, executable, and DLL SHA-256 hashes are pinned and checked
before use. Windows' 7-Zip installer is unpacked as an archive; it is never run
as an installer or added to PATH. Only the two named carrier directories are
extracted, then their original Apple signatures are checked again.

Runtime/dependencies, helpers, pending downloads, and manually exported packs are outside the
payload cache cap. No helper binary or full firmware image is shipped in this
repo or embedded in the CLI. An unfamiliar image container, unsupported APFS
feature, or changed helper output stops preparation without writing to the phone.

## Prepare bundles with GitHub Actions

Use [Prepare carrier pack](https://github.com/ThomasPServo/LightSpeedSwap/actions/workflows/carrier-pack.yml)
to do the large download and extraction on a GitHub-hosted Mac, Windows, or
Linux runner. Run `status` locally, then choose **Run workflow**, select `host`,
and enter its four public fields:
`product`, `hardware`, `version`, and `build`. Do not enter SIM identifiers.
Leave `firmware_url` blank for exact-build lookup, or provide the public Apple
IPSW URL for a beta/RC that is not indexed. Running the workflow requires write
access to the repository; other users can run it in their own fork.

After the job succeeds, download and unzip its `LightSpeedSwap-carrier-pack-…`
artifact. It contains one small `.carrierpack` with both bundles, `provenance.json`,
and `SHA256SUMS.txt`. With the matching phone connected, import it and switch:

```sh
python3 LightSpeedSwap.pyz setup-device --bundle-pack /path/to/LightSpeedSwap-….carrierpack
python3 LightSpeedSwap.pyz switch --to wholesale
```

The CLI verifies the pack again against the connected phone's exact model,
board, version, and build. The same pack supports `--to mvno`. The workflow
does not contact a phone or create a SIM selector. The existing CLI already
supports this import; no app update is needed.

The job fetches a fresh firmware image even if that identity is included in the
CLI. It checks the manifest, complete downloaded ZIP member CRC, both original
Apple signature sets, and board overrides before publishing. The receipt records
image/manifest/file hashes and the workflow commit. It uploads no IPSW, decrypted
image, or device identifiers, and does not add generated packs to git. Artifacts
expire after 14 days, so keep your downloaded pack if you need it later.

The runner checks free space first. When needed, the Mac runner reclaims unused
Xcode applications and the Linux runner reclaims unused Android/.NET SDKs.
Windows selects the temporary drive with the most free space. This space-preparation
script refuses to run outside disposable GitHub-hosted jobs. Extraction stops
before downloading if insufficient space remains; unusually
large future images can need more space. Unknown formats or failed validation
produce no artifact. Prepared packs establish file compatibility, not successful
on-phone activation. Firmware bundles may also be older than a carrier-only
update; the existing downgrade checks still apply.

For a request tracked in git, edit only the public fields in
[`.github/carrier-pack-request.json`](.github/carrier-pack-request.json) and commit
it to `main`. This also triggers preparation. Ordinary source commits do not
start a large firmware download. The standalone builder can run on a local Mac,
Windows PC, or Linux machine (use x64 Python on Windows):

```sh
python -m pip install -r requirements.txt
python build_carrier_pack.py --request .github/carrier-pack-request.json --output-dir ./prepared-pack
```

The output directory must not already exist. The runner space-cleanup script is
not needed for local use. Each local host still needs the temporary disk space
described above.

## Compatibility and evidence

See [VALIDATION.md](VALIDATION.md) for actual firmware and host test coverage.
The user's physical confirmation covers both directions on
**iPhone19,2 / V63AP / iOS 27.2 / 24B119**, with reboot needed to refresh remaining
settings. The owner also confirms **SA and the UC indicator working on a US
iPhone 18 Pro**. The SA/UC report does not separately identify the CLI revision
or test method. On **iPhone19,3 / V64AP / 27.4 / 24D5036h**, the
[issue #4 reporter](https://github.com/ThomasPServo/LightSpeedSwap/issues/4#issuecomment-7777600608) confirmed preparation of both 74.5.1 bundles
and a Wholesale refresh after restart. MVNO switching and cellular service
on that build remain unconfirmed. Other phone/build combinations are experimental.

Future versions with the supported formats can be prepared without changing a
model/build list. Changed signature keys, unknown signing formats, missing carrier
files, ambiguous OS images, or unusable USB metadata stop clearly. Synthetic
future-version tests establish parser behavior only. They cannot guarantee that
a future iOS release will retain this selector/install mechanism.

The selected line must already report MVNO or Wholesale, an IMSI beginning
`310240` or `310260`, a usable ICCID, and a nonempty GID1. `--gid1` accepts a
confirmed value when unavailable; a supplied value cannot shorten a reported
GID1 and broaden its match. No carrier name or log guess supplies missing IDs.

With multiple lines, select the exact `Slot` value from status using `--slot`.
Identifiers must belong to that line; root metadata is never borrowed from a
different line. If two T-Mobile lines match the same selector, temporarily
disable the other line yourself. The app does not disable SIMs.

Regular **T-Mobile (`TMobile_US`), AT&T, and Verizon are rejected as selected
targets**. Packages contain only the chosen MVNO/Wholesale bundle and a selector
derived from that line's full identity. Other line identities never enter that
selector. Offline isolation checks do not establish physical dual-SIM behavior.

## eSIM hygiene and returning to the original bundle

New selectors use the **full IMSI, full ICCID, and GID1**. Removal or ordinary
replacement of the eSIM makes that selector stop matching, including a replacement
with the same old seven/nine-digit prefixes. This behavior was checked against
24B119 parser/scoring machine-code excerpts; it is not a physical replacement test.
The native comparison remains prefix-based, not a new exact-equality API. Reusing
the same full SIM identities can reactivate an installed selector.

Before an installation, the app records the original bundle name in a small
private host receipt. It stores keyed fingerprints of the device/SIM identity,
not the identifiers themselves or a copy of phone settings. Failed or interrupted
operations keep their original baseline and are marked unconfirmed. To return
the same SIM to its recorded original bundle using currently verified files:

```sh
python3 LightSpeedSwap.pyz revert
```

A different SIM cannot inherit that receipt. `status` reports the baseline and
whether software changed since the last operation. Keep the state directory if
you want `revert` to remember it. Clearing the payload cache preserves receipts.

**Upgrading from the earlier prefix-selector app:** that existing selector does
not disappear merely because this release uses a narrower one. For the original
MVNO baseline in the earlier experiment, run once on the same SIM:

```sh
python3 LightSpeedSwap.pyz migrate-legacy --original mvno
python3 LightSpeedSwap.pyz switch --to wholesale
```

Migration replaces that known broad selector's payload with the specified
original bundle, then restarts and verifies. It refuses ambiguous simultaneous
T-Mobile lines. Do not supply an original bundle you do not know. This command
has not been physically tested, and does not remove other historical selectors.

**This is functional isolation and baseline restoration, not a clean uninstall.**
Installed files and normal carrier aliases can remain. The reviewed paired-USB
service exposes carrier installation, not a validated carrier-removal operation.
A CLI cannot delete files or react while closed/disconnected. Automatic return to
the exact pre-run filesystem state after deleting an eSIM is therefore not claimed.

## iOS and carrier updates

After an iOS update, run `setup-device` again. Payload identity includes the exact
new version/build, so an old firmware cache is never silently reused. Then run
`switch` for the desired target. Even when its bundle identifier is already active,
a newer prepared carrier version is installed and verified by version as well as
SIM identity. A newer active carrier version is never replaced with older files.

Run `status` after updating iOS or carrier settings. Its `carrier_updates` section
compares the selected line with both locally verified targets:

| Action | Meaning / next step |
| --- | --- |
| `matches_prepared_version` | The active target/version matches the prepared files; this is not an online latest-version check. |
| `refresh_available` | A newer version of the active target is prepared; run `switch --to mvno` or `switch --to wholesale` to apply it. |
| `switch_available` | The other target is prepared at a version that would not downgrade the selected line. |
| `newer_signed_pair_required` | The phone reports newer settings than this target; import a current signed pair before switching to it. |
| `select_one_line` / `unsupported_line` | Select the intended supported line with `--slot`; no compatibility inference is made for other carriers. |
| `unknown_active_version` | The reported version cannot be ordered safely; switching stops until valid metadata is available. |

These comparisons do not prove installation, SIM eligibility, or the latest
Apple carrier release. The usual SIM and signature checks still run before an
install. An installed custom selector can hide a newer broad OTA candidate, so
matching versions alone do not prove that no carrier update exists.

To deliberately prepare the same firmware again, use:

```sh
python3 LightSpeedSwap.pyz setup-device --refresh
```

This downloads the exact firmware again and can require several GB. An explicit
`--firmware-url` also fetches that image even if a payload is already prepared.
Neither operation discovers carrier-only updates. Refreshes and pack imports
cannot replace a newer cached or included version for either target. The
comparison runs under the cache writer lock, so a newer pair imported during a
long download is preserved. A new iOS build gets its own exact-build cache entry. After an app update, a
newer included pair takes precedence over an older cache; a newer cache also
takes precedence over older included files. If each pair has a newer version of
a different target, switching stops until a complete current pair is imported.

If Apple ships a carrier-only update newer than the firmware's bundled files,
prepare the exact firmware first, then import both original signed update IPCCs:

```sh
python3 LightSpeedSwap.pyz update-carriers --mvno-ipcc MVNO.ipcc --wholesale-ipcc Wholesale.ipcc
python3 LightSpeedSwap.pyz switch --to wholesale
```

Both identities, signatures, board overrides, versions, and a declared minimum
OS version are checked. An invalid/incomplete/downgrade pair leaves the cache
untouched. Importing updates is host-only; it does not install them. An exported
pack preserves the carrier-update provenance. Minimum OS requirements are also
enforced when preparing firmware, importing packs, and reading cached payloads.
Each target is compared with its own previous version, allowing MVNO and Wholesale
version numbers to evolve separately while keeping the active-version downgrade guard.

This does not promise automatic Apple OTA behavior: an installed custom selector
can outrank later broad carrier candidates. Reconnect and refresh after updates.
There is no background updater, no invented download URL for unavailable carrier
IPCCs, and no guarantee of compatibility with an unreleased iOS selector mechanism.

One install has a 75-second limit, reboot/reconnect has a 180-second limit, and
same-SIM activation verification has a 30-second limit. A 420-second process
deadline also bounds uncooperative service cleanup. An installer success alone
does not prove activation. Failures do not trigger repeated installs or restarts.
An accepted operation cannot be undone by timing out; reconnect and run status.

Check voice, data, and IMS service on the phone after a switch. Returning to
MVNO replaces this selector's payload; it does not remove unrelated historical
experiments. SIM, carrier, and OS updates can change selection.

## Other commands

```sh
python3 LightSpeedSwap.pyz doctor
python3 LightSpeedSwap.pyz prepare --to wholesale --output Wholesale-selector.ipcc
python3 LightSpeedSwap.pyz diagnose --seconds 45 --output carrier-diagnostic.json
python3 LightSpeedSwap.pyz --version
```

`doctor` checks the local runtime and included signatures without a phone.
`prepare` creates a private package without installing it. `diagnose` reads a bounded,
redacted trace; review it before sharing. No reports are uploaded. Full IMSI,
ICCID, and UDID are never uploaded. Full IMSI/ICCID appear in the private selector
package and its on-phone directory name, and may appear in device logs; do not
share that IPCC. Host restoration receipts contain only keyed fingerprints.
Firmware lookup sends only the public product model to IPSW.me and, on fallback,
the public iOS build number to AppleDB. Neither receives SIM or device identifiers.

Exit codes: `0` success/already active; `2` prerequisite/error; `3` activation or
reboot unconfirmed; `4` manual reboot required; `124` hard deadline; `130` interrupted.

## Development

```sh
python -m pip install -r requirements.txt
python -m unittest -q
python build_cli.py
```

The build produces only `dist/LightSpeedSwap.pyz` and its checksum. Its stored
outer ZIP members make the output reproducible across Python/zlib versions;
the carrier pack inside is already compressed. Tests never access a phone.
CI covers Python 3.11–3.14 on Linux, Windows, Apple Silicon macOS, and Intel
macOS 15. Separate Intel macOS 15 and 26 jobs exercise the actual zipapp setup
with Python 3.14, unavailable compilers/OpenSSL development files, an incomplete
old environment, and repeated setup. They verify that restoration records and
cached files survive, and that the crypto extension has no Homebrew linkage.
These are host setup tests, not physical USB/iPhone tests or a promise that
every obsolete macOS release supports the dependency set.

Release publishing is separate from firmware preparation. The
[`Publish release`](.github/workflows/release.yml) workflow validates the version
and SHA-256 in [`.github/release-request.json`](.github/release-request.json),
rebuilds the CLI byte-for-byte, and publishes only the CLI and its checksum as
release assets. Update the request and `RELEASE_NOTES.md` for a new version.
Publishing waits for all compatibility and Intel setup checks to pass.
Existing releases are never overwritten automatically.

Dependencies: [pymobiledevice3](https://github.com/doronz88/pymobiledevice3),
[cryptography](https://github.com/pyca/cryptography), and optional
[blacktop/ipsw](https://github.com/blacktop/ipsw/tree/v3.1.741) and
[7-Zip](https://github.com/ip7z/7zip/releases/tag/26.05) helpers.
The downloaded 7-Zip helper retains its original `License.txt`; its source and
licensing terms are available in the [upstream repository](https://github.com/ip7z/7zip/blob/26.05/DOC/License.txt).
Apple carrier files remain unmodified and are not relicensed as application code.
