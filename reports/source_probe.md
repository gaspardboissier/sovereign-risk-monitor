# Probe of daily country 10Y yield sources
Python 3.10.12 · values shown only up to 2022-12-30

## Bundesbank (German Federal securities, daily)

| Series | Answers | First | Last | Obs | Control value (end 2022) | Note |
|---|---|---|---|---|---|---|
| DE 02Y | NO | - | - | - | - | ProxyError: HTTPSConnectionPool(host='api.statistiken.bundesbank.de', port=443): Max retries |
| DE 05Y | NO | - | - | - | - | ProxyError: HTTPSConnectionPool(host='api.statistiken.bundesbank.de', port=443): Max retries |
| DE 10Y | NO | - | - | - | - | ProxyError: HTTPSConnectionPool(host='api.statistiken.bundesbank.de', port=443): Max retries |
| DE 30Y | NO | - | - | - | - | ProxyError: HTTPSConnectionPool(host='api.statistiken.bundesbank.de', port=443): Max retries |
Wildcard check failed: ProxyError

## Banque de France Webstat (base FM)

BDF_API_KEY missing in .env -> create a free account on webstat.banque-france.fr, generate a key, paste it in .env, run again.

## ECB IRS (monthly averages, fallback)

| Series | Answers | First | Last | Obs | Control value (end 2022) | Note |
|---|---|---|---|---|---|---|
| DE 10Y monthly | YES | 2004-09-01 | 2026-10-01 | 266 (monthly?) | 2022-12-01: 2.085 | M.DE.L.L40.CI.0000.EUR.N.Z |
| FR 10Y monthly | YES | 2004-09-01 | 2026-10-01 | 266 (monthly?) | 2022-12-01: 2.620 | M.FR.L.L40.CI.0000.EUR.N.Z |
| IT 10Y monthly | YES | 2004-09-01 | 2026-10-01 | 266 (monthly?) | 2022-12-01: 4.257 | M.IT.L.L40.CI.0000.EUR.N.Z |
| ES 10Y monthly | YES | 2004-09-01 | 2026-10-01 | 266 (monthly?) | 2022-12-01: 3.088 | M.ES.L.L40.CI.0000.EUR.N.Z |
