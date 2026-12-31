# Single-station hardware rehearsal

[Engineering guides](README.md) · [简体中文](single-station-hardware.zh-CN.md)

Use an idle ST-03 test station, an anonymous `OUT-0081` label and a fresh output folder for each attempt. The default commands simulate a normal run, a frame gap and an unstable scale. Review the expected failure reports before continuing to the next case.

```powershell
.\field-station.cmd --output artifacts\st03\normal01
.\field-station.cmd --visual FRAME_GAP --output artifacts\st03\gap01
.\field-station.cmd --fault SCALE_DRIFT --output artifacts\st03\drift01
```

Record the report digest separately. Verify the normal run with `.\field-station.cmd --verify artifacts\st03\normal01 --sha256 $pin`, where `$pin` is the trusted report SHA-256. Compare the attempts with `.\field-station.cmd --summary artifacts\st03`. The gap and drift must remain visible in their own records.

## Prepare a physical trial

Copy the [serial profile](../config/sites/field_serial.example.json) and [camera profile](../config/sites/field_camera.example.json) to a protected local directory. Inventory the approved hardware with `.\field-station.cmd --list-serial` and `.\field-station.cmd --list-cameras` after installing the documented drivers. Match vendor, product and serial identity, verify the scale protocol and confirm the top and side views.

Stop if the wrong device appears, a partial scan crosses reconnect, the weight lies outside video coverage or a decoded clip disagrees. Preserve the attempt and test a fresh parcel after correction. Repeat with ordinary, insulated and repacked boxes across both lighting periods. Have a second person inspect seal visibility and adjacent labels. A simulated pass leaves the physical checks open.
