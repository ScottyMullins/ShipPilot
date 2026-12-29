# Roadmap

[简体中文](ROADMAP.zh-CN.md)

**Where we are:** the whole journey works from order to signed evidence, but only with **simulated devices and orders**.

**The rule for what comes next:** finish everything that needs **no hardware**, ship it, then connect devices **one kind at a time**.

```mermaid
flowchart LR
  N[Now: 1.9 trial] --> A[Stage 1: ready to use without hardware] --> B[Stage 2: real devices] --> C[Stage 3: real business]
```

## Stage 1 · No hardware needed

### Done, waiting for the 2.0 release

| Work | Done when |
| --- | --- |
| **New look** for the web console and the Windows program | Both share one design. **Each page has exactly one way in** |
| **English and Chinese everywhere**, including generated documents | An exported sheet follows the language of the person who made it |
| **Safer sign-in** | Wrong passwords from a stranger **cannot lock out** the real user |
| **No waiting in line** | One person's large download **does not slow down** everyone else |
| **Open source basics** | License, contribution guide and security contact are in place |

### Still missing before hardware

These three decide whether anyone outside the project can **use it for real**.

| Work | Why it matters | Done when |
| --- | --- | --- |
| **1. Your own warehouse name** | `WH1`, `SHOP-A` and the station numbers are **written into about 90 source files** | A new user names the warehouse, shop and stations during setup |
| **2. Bring in real orders** | Orders can **only be generated**. There is no import | A spreadsheet with order number, item and weight becomes orders, and mistakes are listed line by line |
| **3. Film with a phone or webcam** | It gives **real footage without any integration** | A browser records or uploads a clip, the weight is typed in, and both are sealed like station footage |

### Worth doing, not blocking

- **Keep footage for a set time.** Choose how many days to keep it. **Open cases are never deleted.**
- **A demo with one click.** A visitor sees a finished case **without creating accounts**.
- **Finish the license review of the installer.** It bundles ffprobe under the **GPL**, which asks for its source to be offered alongside. Do this **before promoting public downloads**.
- **Signed installer.** Windows stops warning about an unknown publisher. **This needs a paid certificate.**
- **A device simulator with documentation,** so contributors can write drivers **without owning the device**.

## Stage 2 · Real devices

**Connect in this order.** Each step is useful without the next one.

| Order | Device | Why now | Passes when |
| --- | --- | --- | --- |
| **1** | **Barcode scanner** | Cheapest and simplest. It acts like a keyboard | 200 scans in a row with **no wrong order** |
| **2** | **Scale** | Weight settles most disputes | The reference weight stays **within tolerance** through a full shift |
| **3** | **One camera** | Proves the recording path | No missing frames over a full shift, and **power loss does not lose a clip** |
| **4** | **Second camera** | Adds the side view | Both views carry the same time and parcel |
| **5** | **Several stations** | Only after one station is steady | **24 hours offline**, then every parcel is accounted for |

The driver code for scanners, scales and cameras **exists but has never met a real device**. The [site checklist](现场复验清单.csv) (Chinese) names who signs each item.

## Stage 3 · Real business

**Nothing here starts before Stage 2 has been signed off on site.**

- **Shop platforms.** Read orders and submit appeals through official interfaces.
- **Privacy.** Hide names and addresses in footage **before** it leaves the station.
- **Service promises.** Agree how long recovery may take, then **practise it**.

## What we will not do

- **Automatic refunds or blame.** A person always decides.
- **Face recognition.**
- **Judging real accuracy from synthetic pictures.**

## Decisions still open

| Question | Suggested answer |
| --- | --- |
| Which stage 1 item goes first? | **Your own warehouse name.** Import and webcam both depend on it |
| Which scanner and scale models? | Pick **one of each** and buy two, so there is a spare to test with |
| How long is footage kept? | **90 days**, longer while a case is open |
