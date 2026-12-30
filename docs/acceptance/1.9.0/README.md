# ShipPilot 1.9.0 software checks

The Windows x64 run matched all 4,933 entries in the [previous inventory](../../acceptance/1.8.0/checks.csv), including their names and results. The [new inventory](checks.csv) adds 46 language checks. Counts refer to distinct checks. Repeated runs and screen widths within an existing scenario are counted once.

| Group | Passed |
| --- | ---: |
| Automated cases | 4,018 |
| Browser checks | 925 |
| Regression gate self-tests | 36 |
| Total | 4,979 |

The baseline ran in isolated groups. The six specialist suites covered orders, evidence, assisted review, hosting, recognition and samples. After final wording changes we repeated the affected identity, management and language checks. The order fixture included 100,000 orders and 10,000 service cases. The language suite used a fresh Chromium profile with a Chinese browser locale, then switched languages and reloaded. It exercised sign-in, account administration, five roles and 320, 390, 768, 1024 and 1360 px widths. Desktop checks used isolated Tk windows.

Hardware, commerce and cloud inference were simulated. No warehouse accuracy claim or field acceptance follows from these results. Windows installer trials and hosted CI runs are tracked separately from this count.

See [summary](result.json), [instructions](../../../README.md#check-your-changes) and [language cases](../../../tests/baseline/languages.json).
