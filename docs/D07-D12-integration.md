# Station integration and return intake

[Engineering guides](README.md) · [简体中文](D07-D12-integration.zh-CN.md)

Use the D07–D12 lab for the interval between accepting a case and closing a parcel. The [runtime](../lab/runtime.py) starts a separate PostgreSQL instance and a local SQLite station store. Reopening the page reconnects to that run. Ending the temporary service ends the experiment. Save any permitted synthetic test output before stopping it.

## Exercise one parcel

1. Import the demo order `O-2601`. Open the after-sales request and verify its store, order and expected quantities. Check that an accepted request can wait for the physical return.
2. Inspect the station assignment, self-test and camera previews. A camera interruption needs an explicit recovery or a recorded gap. Avoid transferring a parcel to another station while the first one still owns the job.
3. Send one complete scanner frame. Confirm that a repeated scan does not start a second recording. Test cancellation halfway through a frame and repeat with an ordinary text field in focus.
4. Bring the simulated scale to zero. Place the parcel, wait for a stable reading and check the locked weight against the trace. Test an invalid checksum, a repeated sequence and a moving load separately.
5. Record which objects were weighed, absent or left unmeasured. Preserve those distinctions when documenting a return. Close the parcel and follow the [sealing procedure](D13-D18-integration.md).

## Validate equipment separately

For physical trials, record each device serial number, port, firmware, camera angle and fallback station. Check scanner disconnects mid-frame, scale zero return, off-center loading and repeated false locks against calibrated weights. Review camera timestamps, pre-scan buffering and sustained recording at full load. The simulated device protocol provides a reproducible test input only.
