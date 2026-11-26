# Probe of daily country 10Y yield sources
Python 3.14.5 · values shown only up to 2022-12-30

## Bundesbank (German Federal securities, daily)

| Series | Answers | First | Last | Obs | Control value (end 2022) | Note |
|---|---|---|---|---|---|---|
| DE 02Y | YES | 2004-09-01 | 2026-11-26 | 5652 (daily) | 2022-12-30: 2.590 | D.I.ZST.ZI.EUR.S1311.B.A604.R02XX.R.A.A._Z._Z.A |
| DE 05Y | YES | 2004-09-01 | 2026-11-26 | 5652 (daily) | 2022-12-30: 2.470 | D.I.ZST.ZI.EUR.S1311.B.A604.R05XX.R.A.A._Z._Z.A |
| DE 10Y | YES | 2004-09-01 | 2026-11-26 | 5652 (daily) | 2022-12-30: 2.530 | D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A |
| DE 30Y | YES | 2004-09-01 | 2026-11-26 | 5652 (daily) | 2022-12-30: 2.360 | D.I.ZST.ZI.EUR.S1311.B.A604.R30XX.R.A.A._Z._Z.A |

Wildcard check (D.I.ZST.ZI.EUR.S1311.B.A604..R.A.A._Z._Z.A): HTTP 400

## Banque de France Webstat (base FM)

Catalogue: HTTP 200
Datasets: bpm6-a-n-fr-w1-s1-s1-t-c-se-_z-_z-_z-eur-_t-_x-n-all, bpm6-q-n-fr-w1-s1p-s1-le-l-fa-d-f-_z-eur-_t-_x-n-all, bpm6-q-n-fr-w1-s1-s1-t-b-d45-_z-_z-_z-eur-_t-_x-n-all, bpm6-a-n-fr-w1-s1-s1-t-b-d4p-_t-f-_z-eur-_t-_x-n-all, fatso-a-k66-ent-fr-cz, bpm6-q-n-fr-w1-s1p-s1-le-l-fa-o-f4-t-eur-_t-n-n-all, hicp-a-es-n-056100-4d0-inw, bpm6-q-n-fr-w1-s121-s1-t-b-d4p-r-f-_z-eur-_t-_x-n-all, cer-a-fr-602-06-s-_z-pp-_z-_z-_45-x-_z, dwa1-q-fr-s14-a-le-f511-wsx-eur_r_pop-s-n, fatso-a-k66-tur-fr-hu, bpm6-a-n-fr-jp-s1-s1-t-b-sd-_z-_z-_z-eur-_t-_x-n-all, fatso-a-k66-tur-fr-hk, fatso-a-k64-emp-fr-ae, fatso-a-k64-tur-fr-dk, dwa1-q-fr-s14-a-le-nun-wsu-eur_r_nh-s-n, fatso-a-k64-tur-fr-u2, fatso-a-k64-ent-fr-mu, bpm6-q-n-fr-w1-s1-s1-t-b-d2-_z-_z-_z-eur-_t-_x-n-all, dwa1-q-fr-s14-a-le-f52-d8-eur_r_pop-s-n, bpm6-q-n-fr-w1-s1-s1-t-b-sk-_z-_z-_z-eur-_t-_x-n-all, bsi-q-fr-n-a-l20-a-1-mt-2250-z01-e, fatso-a-k66-tur-fr-gr, bpm6-q-n-fr-w1-s1-s1-t-c-sa-_z-_z-_z-eur-_t-_x-n-all, fatso-a-k66-emp-fr-es, hicp-a-nl-n-056100-4d0-inw, bpm6-a-n-fr-j9-s1-s1-t-b-sj-_z-_z-_z-eur-_t-_x-n-all, fatso-a-k64-emp-fr-ml, bpm6-a-n-fr-w1-s1-s1-t-b-d4p-r-f-_z-eur-_t-_x-n-all, fatso-a-k66-tur-fr-in, fatso-a-k66-emp-fr-it, bpm6-a-n-fr-w1-s1-s1-t-b-sa-_z-_z-_z-eur-_t-_x-n-all, icp-m-es-n-056100-4-inx, fatso-a-k64-ent-fr-gb, bpm6-a-n-fr-w1-s1-s1-t-b-sk-_z-_z-_z-eur-_t-_x-n-all, bpm6-a-n-fr-i9-s1-s1-t-d-sg1-_z-_z-_z-eur-_t-_x-n-all, bpm6-q-n-fr-w1-s1-s1-t-d-d1-_z-_z-_z-eur-_t-_x-n-all, bpm6-a-n-fr-ch-s1-s1-le-a-fa-d-f-_z-eur-_t-_x-p-all, fatso-a-k64-tur-fr-cl, dwa1-q-fr-s14-n-le-nwa-d6-eur_r_nh-s-n, cer-a-fr-602-06-s-_z-pp-_z-ld1-z-x-_z, dwa1-q-fr-s14-a-le-nun-wsr-eur_r_nh-s-n, fatso-a-k66-tur-fr-lt, bsi-q-si-n-a-a20-a-1-u9-00nb-z01-e, dwa1-q-fr-s14-a-le-nun-hso-eur_r_nh-s-n, fatso-a-k66-tur-fr-nz, fatso-a-k64-tur-fr-mf, fatso-a-k64-emp-fr-dj, fatso-a-k66-ent-fr-mt, bpm6-q-n-fr-w1-s1-s1-t-b-d4o-_z-_z-_z-eur-_t-_x-n-all

Daily FM series matching '10 ans' / '10Y':

- `FM.D.FR.EUR.FR2.BB.FRMOYTEC10.HSTA` Constant maturity rate 10 years
- `FM.D.FR.EUR.FR2.BB.FRMOYTEC25.HSTA` Constant maturity rate 25 years
- `FM.D.FR.EUR.FR2.BB.FRMOYTEC30.HSTA` Constant maturity rate 30 years
- `FM.D.FR.EUR.FR2.MR.FRFECT_TEC5_005.IDX` Derivate yield government bonds 3 to 7 years maturity
- `FM.D.FR.EUR.FR2.MR.FRPULT_TEC10_025.IDX` Derivate yield public sector loans  over 7 years maturity
- `FM.D.FR.EUR.FR2.BB.FRMOYTEC15.HSTA` Constant maturity rate 15 years
- `FM.D.FR.EUR.FR2.BB.FRMOYTEC20.HSTA` Constant maturity rate 20 years
- `FM.D.FR.EUR.FR2.BB.FRMOYTEC2.HSTA` Constant maturity rate 2 years
- `FM.D.FR.EUR.FR2.BB.FRMOYTEC3.HSTA` Constant maturity rate 3 years
- `FM.D.FR.EUR.FR2.BB.FRMOYTEC5.HSTA` Constant maturity rate 5 years
- `FM.D.FR.EUR.FR2.BB.FRMOYTEC7.HSTA` Constant maturity rate 7 years
- `FM.D.FR.EUR.FR2.MM.FRTHE.HSTA` Weekly rate of government bonds with a maturity over 7 years
- `FM.D.FR.EUR.FR2.MM.FRTHO.HSTA` Weekly rate of the primary market in emissions over 7 years
- `FM.D.FR.EUR.FR2.MR.FRFELT_TEC10_005.IDX` Derivate Yield government bonds  over 7 years maturity
- `FM.D.FR.EUR.FR2.MR.FRPRLT_TEC10_025.IDX` Derivate yield private sector loans  over 7 years maturity
- `FM.D.FR.EUR.FR2.MR.FRPUCT_TEC5_025.IDX` Derivate yield public sector loans  3 to 7 years maturity

| Series | Answers | First | Last | Obs | Control value (end 2022) | Note |
|---|---|---|---|---|---|---|
| FM.D.FR.EUR.FR2.BB.FRMOYTEC10.HSTA | YES | 2004-11-03 | 2026-11-26 | 5649 (daily) | 2022-12-30: 3.020 |  |
| FM.D.FR.EUR.FR2.BB.FRMOYTEC25.HSTA | YES | 2006-10-24 | 2026-11-26 | 5138 (daily) | 2022-12-30: 3.220 |  |
| FM.D.FR.EUR.FR2.BB.FRMOYTEC30.HSTA | YES | 2006-10-02 | 2026-11-26 | 5158 (daily) | 2022-12-30: 3.160 |  |
| FM.D.FR.EUR.FR2.MR.FRFECT_TEC5_005.IDX | YES | 2004-11-04 | 2026-11-26 | 1151 (daily) | 2022-12-29: 2.830 |  |
| FM.D.FR.EUR.FR2.MR.FRPULT_TEC10_025.IDX | YES | 2004-11-04 | 2026-11-26 | 1151 (daily) | 2022-12-29: 3.270 |  |
| FM.D.FR.EUR.FR2.BB.FRMOYTEC15.HSTA | YES | 2004-11-03 | 2026-11-26 | 5648 (daily) | 2022-12-30: 3.240 |  |
| FM.D.FR.EUR.FR2.BB.FRMOYTEC20.HSTA | YES | 2004-11-03 | 2026-11-26 | 5647 (daily) | 2022-12-30: 3.270 |  |
| FM.D.FR.EUR.FR2.BB.FRMOYTEC2.HSTA | YES | 2004-11-03 | 2026-11-26 | 5649 (daily) | 2022-12-30: 2.770 |  |
| FM.D.FR.EUR.FR2.BB.FRMOYTEC3.HSTA | YES | 2004-11-03 | 2026-11-26 | 5648 (daily) | 2022-12-30: 2.690 |  |
| FM.D.FR.EUR.FR2.BB.FRMOYTEC5.HSTA | YES | 2004-11-03 | 2026-11-26 | 5649 (daily) | 2022-12-30: 2.780 |  |
| FM.D.FR.EUR.FR2.BB.FRMOYTEC7.HSTA | YES | 2004-11-03 | 2026-11-26 | 5648 (daily) | 2022-12-30: 2.810 |  |
| FM.D.FR.EUR.FR2.MM.FRTHE.HSTA | YES | 2004-11-04 | 2026-11-26 | 1151 (daily) | 2022-12-29: 3.070 |  |
| FM.D.FR.EUR.FR2.MM.FRTHO.HSTA | YES | 2004-11-04 | 2026-11-26 | 1150 (daily) | 2022-12-29: 3.270 |  |
| FM.D.FR.EUR.FR2.MR.FRFELT_TEC10_005.IDX | YES | 2004-11-04 | 2026-11-26 | 1151 (daily) | 2022-12-29: 3.070 |  |
| FM.D.FR.EUR.FR2.MR.FRPRLT_TEC10_025.IDX | YES | 2004-11-04 | 2026-11-26 | 1151 (daily) | 2022-12-29: 3.270 |  |

## ECB IRS (monthly averages, fallback)

| Series | Answers | First | Last | Obs | Control value (end 2022) | Note |
|---|---|---|---|---|---|---|
| DE 10Y monthly | YES | 2004-09-01 | 2026-10-01 | 266 (monthly?) | 2022-12-01: 2.085 | M.DE.L.L40.CI.0000.EUR.N.Z |
| FR 10Y monthly | YES | 2004-09-01 | 2026-10-01 | 266 (monthly?) | 2022-12-01: 2.620 | M.FR.L.L40.CI.0000.EUR.N.Z |
| IT 10Y monthly | YES | 2004-09-01 | 2026-10-01 | 266 (monthly?) | 2022-12-01: 4.257 | M.IT.L.L40.CI.0000.EUR.N.Z |
| ES 10Y monthly | YES | 2004-09-01 | 2026-10-01 | 266 (monthly?) | 2022-12-01: 3.088 | M.ES.L.L40.CI.0000.EUR.N.Z |
