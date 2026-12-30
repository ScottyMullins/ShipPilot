# Regional settings

[简体中文](regional-settings.zh-CN.md) · [Engineering guides](README.md) · [Online workstation](ONLINE.md)

Sign in with a supervisor account. In the management workspace, open **Stations & devices → Regional settings**. The same controls are available in the hosted Windows workstation and a browser. Account administration alone does not grant access to business settings.

## Set up a warehouse

1. Choose the country or region that best describes the site. Review the time zone, number format, currency and sample amount. A Canadian site in Vancouver, for example, can select Canada and then change the zone to `America/Vancouver`.
2. Choose a warehouse and factory, or enter your own names. The examples are for simulated work. Named companies do not operate these demo sites or endorse the software.
3. Add carriers and sales platforms from the directory. Put the preferred code first. Each list accepts 1–24 unique codes. Use an initial letter followed by letters, digits, underscores or hyphens, up to 32 characters. The editor converts codes to uppercase.
4. Select **Save settings**. Reload another signed-in workbench and check the selection. If another supervisor saved first, reload the saved settings before retrying. Paired stations read the central copy.

For a new site the interface starts in English, with US formatting, US dollars and Los Angeles time. Choose **中文** in the language selector to switch interface text. The selection stays on that device or browser. A preset can change local formatting without changing anyone's interface language.

## Preset directory

| Region | Format | Time zone | Currency | Example platforms | Example carriers |
| --- | --- | --- | --- | --- | --- |
| United States | en-US | America/Los_Angeles | USD | Amazon, eBay, Walmart, Sam's Club | UPS, FedEx, USPS |
| United Kingdom | en-GB | Europe/London | GBP | Amazon, eBay, Argos | Royal Mail, DPD |
| Canada | en-CA | America/Toronto | CAD | Amazon, Walmart, Shopify | Canada Post, Purolator |
| Australia | en-AU | Australia/Sydney | AUD | Amazon, eBay, Woolworths | Australia Post, StarTrack |
| Japan | ja-JP | Asia/Tokyo | JPY | Rakuten, Amazon, Yahoo! Shopping | Yamato, Sagawa |
| Singapore | en-SG | Asia/Singapore | SGD | Shopee, Lazada | SingPost, Ninja Van |
| France | fr-FR | Europe/Paris | EUR | Cdiscount, Fnac | Colissimo, Chronopost |
| Germany | de-DE | Europe/Berlin | EUR | eBay, OTTO | DHL, Hermes |
| China | zh-CN | Asia/Shanghai | CNY | Taobao, Tmall, JD.com | SF Express, JD Logistics |
| Russia | ru-RU | Europe/Moscow | RUB | Ozon, Wildberries | Russian Post, CDEK |
| South Korea | ko-KR | Asia/Seoul | KRW | Coupang, Naver Smart Store | CJ Logistics, Hanjin |
| Hong Kong | zh-HK | Asia/Hong_Kong | HKD | HKTVmall, Carousell | SF Express, Hongkong Post |

The [directory](../config/regions.json) provides the complete lists. The [sample catalog](../config/markets.json) supplies illustrative prices, shops and origins. Selecting a carrier or platform labels a simulation. It never provisions credentials, buys freight, submits appeals or authorizes payments. Verified export rules are a separate control.

## Check the result

Generate orders only in a fresh rehearsal environment. The new ledger takes the selected market and currency. Try a dispatch with a second carrier, sign out, and look up the same parcel again. Changing the site afterwards leaves the parcel's recorded carrier, sale amount and ledger currency intact. A ledger supports one currency. To rehearse another, use a separate fresh data directory. There is no exchange-rate conversion.

Time filters use the warehouse calendar, including the day of a daylight-saving change. If a typed time is skipped or repeated by a clock change, choose an unambiguous minute. Existing evidence keeps its signed timestamps. Old order ledgers without currency metadata retain CNY. JPY and KRW claims use whole units.

## Operations and API

Authenticated clients load `GET /region`. A supervisor saves with `POST /region` using the normal same-origin session headers and a unique UUID in `Idempotency-Key`. Send only `revision`, `country`, `locale`, `time_zone`, `currency`, `warehouse`, `factory`, `carriers` and `platforms`. A stale revision returns HTTP 409. The business transaction records the accepted settings and the audit event. Include the business database in backups.

AI spending has an independent accounting calendar. A new usage ledger defaults to Los Angeles. A provider tariff may specify an IANA `billing_zone` before the first charge. A previously used ledger keeps its original calendar and billing currency. Confirm the displayed billing day before reconciling a provider statement.
