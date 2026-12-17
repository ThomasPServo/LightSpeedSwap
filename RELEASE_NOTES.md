# LightSpeedSwap 0.7.6

This release corrects the `TMobile_MVNO_US (2/2 groups)` signature error reported in [issue #5](https://github.com/ThomasPServo/LightSpeedSwap/issues/5) on the iPhone 17 Pro Max. We reproduced the failure with Apple's restore image for `iPhone18,2 / V54AP` and verified both original carrier bundles.

**Every iPhone in the iOS 27.4 beta build 24D5036h restore catalog is covered.** The CLI includes Apple-signed MVNO and Wholesale 74.5.1 files for all 35 iPhone identifiers. It selects the matching model, board and build automatically. On this build, you can skip the firmware download and separate carrier pack.

For other builds, `setup-device` may still need to download firmware. For a new developer build, it checks the exact device and manifest, verifies the decrypted OS image against the manifest and checks both complete carrier bundles. Future betas depend on Apple making matching firmware available and all checks passing.

## Upgrade

Download **LightSpeedSwap.pyz** and **SHA256SUMS.txt** from the assets below. Check the checksum and replace the old CLI. Keep the existing state folder so your carrier cache and restoration receipts carry over. On Windows, use `py -3` in place of `python3`.

```sh
python3 LightSpeedSwap.pyz setup
python3 LightSpeedSwap.pyz status
python3 LightSpeedSwap.pyz setup-device
python3 LightSpeedSwap.pyz status
```

With two SIMs, use the first `status` output to identify your Light Speed line. Append its exact slot to `setup-device`, the second `status` and any later `switch` command. For example, use `--slot kTwo` only if that is your Light Speed line.

These commands prepare files and check status without installing anything on the phone. If your chosen bundle already shows 74.5.1 on 24D5036h, you can skip reinstalling it.

## What was tested

[Validation results](https://github.com/ThomasPServo/LightSpeedSwap/blob/v0.7.6/VALIDATION.md) cover 31 restore images, 70 carrier bundles and 146 signature groups. The [iPhone 18 Pro Max reporter](https://github.com/ThomasPServo/LightSpeedSwap/issues/4#issuecomment-7777600608) confirmed a Wholesale refresh after restart. Installation and cellular service still need confirmation on the iPhone 17 Pro Max and other models.
