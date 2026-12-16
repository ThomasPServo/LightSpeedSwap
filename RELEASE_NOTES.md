# LightSpeedSwap 0.7.5

Fixes [issue #4](https://github.com/ThomasPServo/LightSpeedSwap/issues/4) on the **iPhone 18 Pro Max (iPhone19,3 / V64AP) running iOS 27.4 beta build 24D5036h**. `setup-device` now verifies the original Apple-signed MVNO and Wholesale 74.5.1 bundles.

[The reporter confirmed](https://github.com/ThomasPServo/LightSpeedSwap/issues/4#issuecomment-7777600608) that a fresh firmware download worked and Wholesale refreshed from 74.0 on the same SIM after restart. Switching to MVNO and voice, data and IMS service on this build remain unconfirmed.

## Upgrade

Replace `LightSpeedSwap.pyz` with the release asset below. Keep your existing state folder so the verified cache and restoration receipts carry over. Use `py -3` in place of `python3` on Windows.

```sh
python3 LightSpeedSwap.pyz setup
python3 LightSpeedSwap.pyz setup-device
python3 LightSpeedSwap.pyz status
```

If you already refreshed Wholesale with the issue #4 test build, check `status` before attempting another install. A matching 74.5.1 version needs no reinstall.

## Optional smaller download for this exact model and build

To skip the large firmware download, save the [72 KB carrier pack](https://raw.githubusercontent.com/ThomasPServo/LightSpeedSwap/v0.7.5/packs/24D5036h/LightSpeedSwap-iPhone19-3-v64ap-27.4-24D5036h.carrierpack) beside the CLI. After `setup`, use the following commands in place of the last two above.

```sh
python3 LightSpeedSwap.pyz setup-device --bundle-pack LightSpeedSwap-iPhone19-3-v64ap-27.4-24D5036h.carrierpack
python3 LightSpeedSwap.pyz status
```

Preparation does not install carrier settings. The CLI uses Apple's independently verified development key only when the model, board, version, build, firmware manifest and both complete bundles match the verified firmware. Every signature group must pass. All other inputs still require production signatures.
