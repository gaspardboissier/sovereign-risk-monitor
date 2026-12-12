# Pre-registration — Sovereign Risk Monitor (desk edition)

Written on 8 December 2026, **before any computation** for the tools below. The commit date of this file is the proof.
Any change made after seeing a result goes in the *Change log* at the end, with its date and reason. Every result is shown, including negative ones ("context, not signal").

The tools are built for the clients of a sovereign sales desk: debt management offices (issuers), supranationals and agencies, central banks (reserve managers). Each tool states the client question it answers and what the salesperson can do with it.

---

## 0. Rules common to all tools

| Item | Rule |
|---|---|
| Data | Daily panel of the course project (ECB AAA curve, U.S. Treasuries, policy rates, EURUSD, VIX, Brent, breakevens), plus Germany daily (Bundesbank, Svensson yields, 1-30Y) and France daily (Banque de France TEC 2-30Y). Italy and Spain: ECB monthly averages only. Point-in-time rules of the course apply unchanged. |
| Timing | Values known at the European close of day *t*. U.S. data used for euro-area outputs are those of *t − 1* (New York closes later), as in the course. |
| Evaluation sample | Expanding-window walk-forward, re-estimation every 1 January, test years **2010-2022**, purge of 20 business days between training targets and the test date. 2023-2026 is evaluated once, after the course final test, with exactly the same code. Both periods are reported. |
| Frequency of evaluation | Fridays only for 20-day horizons (non-overlapping enough to be readable; Newey-West errors handle the rest). |
| Inference | Newey-West standard errors with lag = horizon (20 for monthly, 0 for daily). Tests are one-sided at 5% in the direction stated below. Diebold-Mariano for loss comparisons. |
| No selection | One specification per tool, fixed here. No "best of several" is reported as the result; variants, if any, are labelled sensitivity checks. |
| Units | Yields in %, changes in basis points, EURUSD in % changes. |
| Honesty on data | Swap curves, cross-currency basis and CDS are not available for free; everything is done on government curves and the site says so. |

---

## Tool 1 — Risk and scenarios

**Client questions.** *Issuer:* "How much can my funding cost move before my auction next month?" *Reserve manager:* "What is a realistic range for EURUSD and Bund yields over the next month?" *All:* "Which upcoming events carry the most risk?"
**What the sales does with it.** Quotes a calibrated 1-month range, flags the riskiest dates in the calendar, and frames hedging (timing of a swap or FX hedge) with historical analogues.

### 1a. One-month ranges (rates and EURUSD)
- **Series:** 2Y and 10Y yields (EUR AAA, U.S., Germany, France), 2s10s (EUR, U.S.), EURUSD.
- **Method:** the course method, extended to each series. Centre = forward-implied 1-month change for yields and slopes (the best point forecast found in the course); centre = **zero change for EURUSD** (the FX forward is a worse centre than "no change" in the literature: forward premium puzzle). Scale = HAR forecast of daily volatility (log realised vol over 5, 20, 60 days) × √20. Interval = centre ± q × scale, with q the 80% (and 90%) quantile of |normalised error| over past out-of-sample weeks only (split conformal).
- **Benchmark:** constant-width interval from the same past weeks.
- **Pass:** coverage within ±5 points of the target level overall **and** in volatile weeks (past-only top tercile of HAR volatility), for at least as many series as the constant-width benchmark. Report average width.

### 1b. Event-day risk
- **Events (scheduled only):** ECB monetary policy decisions, FOMC decisions, U.S. CPI releases, U.S. employment reports. Unscheduled meetings (e.g. 2008, March 2020) are excluded because they are not in a forward calendar. Dates: ECB and Federal Reserve official calendars; CPI and employment release dates from the FRED/ALFRED release calendar.
- **Model:** daily log absolute change of the 2Y and 10Y yields (EUR AAA, U.S.) on the HAR terms **plus one dummy per event type** for the day of the event (ECB dummy enters the EUR model on day *t*; U.S. events enter the EUR model on *t + 1*, since they happen after the European close).
- **Benchmark:** the same HAR without dummies.
- **Pass:** Diebold-Mariano on squared forecast errors of log |change|, one-sided, t > 1.65, on 2010-2022 event days and on all days. Report the event-day multiplier (exp of each dummy coefficient) with its confidence interval.
- **Output on the site:** next 4 weeks of events, each with its expected 1-day move in bp (1 standard deviation) for the 2Y and 10Y.

### 1c. Historical analogue scenarios
- **Market snapshot on day *t* (9 variables):** EUR 2Y, U.S. 2Y, EUR 2s10s, U.S. 2s10s, 20-day realised vol of the EUR 10Y and U.S. 10Y, log VIX, 3-month change of EURUSD, 6-month change of the ECB deposit rate minus that of the Fed funds rate (relative policy cycle).
- **Standardisation:** expanding-window mean and standard deviation up to *t* (past only).
- **Neighbours:** k = 10 nearest past dates by Euclidean distance, equal weights; a neighbour must end its 20-day outcome window before *t* (date ≤ *t* − 21 business days); neighbours at least 20 business days apart (greedy selection by distance), so that one episode does not count ten times.
- **Output:** for the 10 analogues, the next-month change of EUR and U.S. 2Y, 10Y, 2s10s, and EURUSD: median, best, worst, and the dates (episodes are named on the site, e.g. "June 2013").
- **Benchmark:** unconditional distribution of all past 20-day changes.
- **Pass:** lower CRPS (continuous ranked probability score) than the unconditional distribution, Diebold-Mariano one-sided at 5%, on 2010-2022 Fridays. **Expected result: probably fails.** If so, the scenarios are shown as narrative context ("what happened last time the market looked like this"), not as forecasts, and the site says so.

---

## Tool 2 — Reserves and hedged yields

**Client questions.** *Central bank / reserve manager:* "Does a U.S. Treasury hedged into euros pay more than a Bund or an OAT?" *Supranational issuing in USD:* "What is my funding cost once converted into euros?"
**What the sales does with it.** Shows the hedged pick-up and its history, opens a discussion on currency allocation and hedge ratio.

### 2a. Hedged yields (descriptive)
- **Formula (3-month rolling hedge, covered interest parity):** U.S. 10Y hedged into EUR ≈ U.S. 10Y − (U.S. 3M − EUR 3M); EUR 10Y hedged into USD ≈ EUR 10Y + (U.S. 3M − EUR 3M). EUR 10Y = AAA curve, Bund and OAT shown side by side.
- **Stated approximation:** the hedge cost uses government 3-month rates (T-bill vs AAA 3M), not interbank rates, and ignores the cross-currency basis. The site labels it "approximate hedge cost".
- **Output:** hedged pick-up in bp, its percentile since 2004, 1-week and 1-month change. No forecast, so no pass/fail test.

### 2b. EURUSD versus rates
- **Model:** rolling OLS over the past 504 business days (2 years) of log EURUSD on: EUR−U.S. 2Y spread, EUR−U.S. 10Y spread, EUR 2s10s, U.S. 2s10s, log VIX, log Brent. Fitted value = "rates-implied EURUSD"; residual = gap in %, with its z-score over the same window.
- **Caveat stated now:** a regression in levels of non-stationary series can be spurious; the gap is a description of where EURUSD stands relative to recent co-movement with rates, not a fair value in the economic sense.
- **Test:** next 20-day log change of EURUSD regressed on the current gap (computed with past data only), 2010-2022 Fridays. **Pass:** negative slope with t < −1.65 **and** out-of-sample R² > 0 against "no change". If it fails, the gap is shown as context only.

### 2c. EURUSD volatility and 1-month range
- Same rule as 1a (centre = no change). Reported in tool 2 on the site because reserve managers read it there.

---

## Tool 3 — Where to issue on the curve

**Client question.** *Debt management office / supranational:* "Which maturity is cheapest for me to issue today, and will that last?"
**What the sales does with it.** Points to the segments where the curve is rich (low yield relative to its neighbours: cheapest to borrow), shows carry and roll-down, and says whether such gaps have historically closed.

### 3a. Principal components (descriptive)
- **Curves:** EUR AAA (3M, 1Y, 2Y, 5Y, 10Y, 30Y), U.S. (same tenors), Germany (1-30Y annual), France (TEC 2, 3, 5, 7, 10, 15, 20, 30).
- **Method:** PCA of daily changes over a rolling 2-year window. Output: variance explained by the first three factors (level, slope, curvature) and their loadings, today versus history.

### 3b. Rich / cheap points and butterflies
- **Rich/cheap:** residual of each maturity's yield after reconstruction with the first three PCs (estimated on levels over the rolling 2-year window), z-score over the same window. **Rich = yield below the reconstruction = cheapest point for an issuer.**
- **Limitation stated now:** the ECB AAA curve and the Bundesbank curve are smoothed (Svensson) fits, so their residuals mostly measure the fit, not market dislocations. Rich/cheap is therefore computed **only on the U.S. constant-maturity curve and the French TEC curve**; Germany and EUR AAA get PCA and butterflies only.
- **Butterflies:** 2s5s10s = 2 × 5Y − 2Y − 10Y and 5s10s30s = 2 × 10Y − 5Y − 30Y, in bp, with 1-year z-score.
- **Carry and roll-down (3 months):** carry = yield(m) − 3M yield; roll-down = yield(m) − yield(m − 0.25), linear interpolation between available tenors.

### 3c. Do the gaps close?
- **Test:** for each rich/cheap residual and each butterfly, regress its change over the next 20 business days on its current value, 2010-2022 Fridays, pooled by curve. **Pass:** negative slope with t < −1.65 and out-of-sample R² > 0 against "no change". Report the implied half-life. If it fails, the site says "these gaps have not reliably closed within a month".

---

## Tool 4 — Central bank tone

**Client question.** *Central banks and issuers:* "Was today's ECB / Fed message more hawkish or dovish than last time, and did the front end react?"
**What the sales does with it.** A one-line read of each statement, consistent across meetings, next to the market reaction.

- **Texts:** ECB monetary policy statements (introductory statement of the press conference) and FOMC statements, scheduled meetings, 2004 onwards, from the official websites.
- **Score:** a **published hawkish/dovish word-pair lexicon, used unchanged** (Apel and Blix Grimaldi, Sveriges Riksbank working paper, 2012 — reference to be checked before coding; if it cannot be obtained, an alternative published lexicon is chosen and logged *before* scoring any statement). Score = (hawkish − dovish) / (hawkish + dovish). The lexicon is not tuned on the statements.
- **Test:** same-day change of the 2Y yield (EUR AAA for the ECB; U.S. 2Y for the Fed) on the change in score since the previous meeting, controlling for the policy-rate change decided that day. **Pass:** positive coefficient, t > 1.65 (one-sided), 2010-2022 meetings. Report the R² gained over the rate change alone.
- **Note:** without market-implied policy expectations (OIS), the control for the decision is crude; the site says so.

---

## Tool 5 — Country spreads

**Client question.** *Issuers and investors:* "Where do OAT, BTP and Bonos trade against the Bund, and how much can that move?"

- **France vs Germany, daily:** TEC 10Y (Banque de France) minus 10Y Svensson yield (Bundesbank). **Stated limitation:** the two series are built differently (interpolated benchmark vs fitted curve), so the level is approximate and changes are more reliable. Cross-check: ECB monthly averages (same method for both countries), shown alongside.
- **Italy, Spain vs Germany:** ECB monthly averages only, labelled "monthly, for context", until a free daily source is confirmed.
- **Output:** level, 1-week and 1-month change, percentile since 2004; 1-month range for OAT-Bund with the rule of 1a (centre = no change).
- **Pass (OAT-Bund range only):** same as 1a.

---

## Change log

| Date | Change | Reason |
|---|---|---|
| 8 Dec 2026, before running tool 1a | Clarifications of 1a: (i) the out-of-sample HAR forecasts start in 2010, so 2010 only feeds the first conformal quantiles and coverage is measured on 2011-2022 (as in the course); (ii) the pass/fail decision is made at the 80% level (the level shown on the site), 90% is reported alongside; (iii) the last evaluation row is 2 Dec 2022 (its 20-day outcome ends before 2023); (iv) the 3-month point of the German and French curves, needed only for the 1-month forward, is the ECB AAA 3M rate (no free daily money-market point by country; effect on the 2Y centre below 1 bp). | Details not written in the first version; fixed before any 1a computation. |
| 8 Dec 2026, before running tool 1b | (i) **Correction of a factual error in 1b:** U.S. CPI and employment reports are released at 8:30 ET = 14:30 CET, *before* the European close used by the ECB curve, so they enter the EUR model on day *t* (same day); only the FOMC (14:00 ET = 20:00 CET) enters the EUR model on *t + 1*. (ii) Log absolute changes use a floor of 0.5 bp: U.S. Treasury yields are quoted to 1 bp (24% of daily 2Y changes are exactly zero in 2010-2022), so a zero means a move below half a basis point. (iii) The HAR terms of 1b are the log realised volatilities over 5, 20 and 60 days up to *t − 1*. (iv) Event-day multipliers are estimated on 2004-2022 (in sample, descriptive) with heteroskedasticity-robust standard errors. | (i) The first version said all U.S. events happen after the European close, which is wrong for 8:30 ET releases. (ii)-(iv) details needed to code the rule. All fixed before any 1b computation. |
| 8 Dec 2026, before running tool 1c | (i) 1c is judged variable by variable (EUR 2Y, EUR 10Y, U.S. 2Y, U.S. 10Y, EUR 2s10s, U.S. 2s10s, EURUSD); the analogues are presented as a forecast only if at least 4 of the 7 pass, otherwise as narrative context. (ii) Standardisation: mean and standard deviation of each snapshot variable over all days up to *t*, applied to *t* and to every candidate date. (iii) The unconditional benchmark uses every past day whose 20-day outcome is known at *t* (same eligibility as the neighbours). (iv) Yields: EUR AAA spot 2Y and 10Y (as in 1a); 2s10s as in the course; realised vol in bp per day over 20 days; EURUSD 3-month change = 100 × log change over 63 business days; policy cycle = change over 126 business days of (ECB deposit rate − effective fed funds rate). | Details needed to code and judge the rule; fixed before any 1c computation. |
| 8 Dec 2026, before running tools 2a and 2b | (i) Newey-West lags on Friday samples: 8 weeks, as in the course (a 20-business-day outcome overlaps 4 Fridays); "lag = horizon" in section 0 meant 20 *days* for daily samples. Tool 1c, already run, used 20 lags on Fridays (more conservative; its conclusion, 0/7, is unchanged with 8). (ii) 2a is shown up to 30 Dec 2022 until the course final test, like every other tool. (iii) 2b timing: the ECB EURUSD reference rate is fixed at 14:15 CET, before the European and U.S. closes, so the gap used on day *t* is computed with all inputs and EURUSD of day *t − 1*; the outcome is the log change of EURUSD from *t* to *t + 20*. (iv) 2b out of sample: every 1 January, intercept and slope of "20-day change on gap" are re-estimated on past Fridays (purged) and used for the next year; R² against "no change" on 2010-2022. The in-sample slope t-statistic uses all 2006-2022 Fridays (the 2-year window needs data from Sept 2004). | (i) Unit mistake in the first version. (ii)-(iv) details needed to code the rule. Fixed before any 2a or 2b computation. |
| 8 Dec 2026, before running tool 3 | (i) U.S. curve for 3a/3b: 3M, 1Y, 2Y, 3Y, 5Y, 7Y, 10Y, 20Y, 30Y (FRED DGS3, DGS7, DGS20 added: with only 6 points, three components leave almost nothing to measure); France: TEC 2-30Y; Germany 1-30Y; EUR AAA 3M-30Y. (ii) Rich/cheap residual of day *t* = yield minus its reconstruction from the first three components of the yield *levels* over the 504 business days ending at *t* (window mean added back); z-score over the same window. (iii) 3c tests, each pooled across the items of one curve: U.S. rich/cheap (9 maturities), France rich/cheap (8), butterflies 2s5s10s and 5s10s30s of each of the four curves (4 tests): 6 tests, each judged on its own. Outcome = value at *t + 20* (computed with the window ending at *t + 20*) minus value at *t*. Standard errors: Driscoll-Kraay (Newey-West, 8 lags, on the cross-sectional sum of scores), robust to correlation across maturities on the same date. Out of sample: pooled slope and intercept re-estimated every 1 January on past Fridays (purged), R² against "no change" on 2010-2022. Half-life = ln 2 / −ln(1 + slope) in months when the slope is negative. | Details needed to code the rule; fixed before any tool-3 computation. |
| 8 Dec 2026, before downloading any statement for tool 4 | Lexicon checked and frozen: Apel and Blix Grimaldi, *The Information Content of Central Bank Minutes*, Sveriges Riksbank Working Paper 261, April 2012, appendix (English translation of the Swedish list), used unchanged. Nouns (stems): inflation, cyclical position, growth, price, wage, oil price, development. Hawkish adjectives: high*, strong*, increasing, increase*, fast*. Dovish adjectives: low* (incl. lower), weak*, decreasing, decreas*, slow*. Operationalisation for English texts, fixed now: case-insensitive; an adjective counts with a noun when it comes before the noun with at most one word in between, inside the same sentence (e.g. "higher inflation", "stronger economic growth"); each noun occurrence counts once ("oil price" takes precedence over "price"); score = (hawkish − dovish) / (hawkish + dovish), 0 when no phrase is found (the paper adds 1, irrelevant for changes). Texts: ECB introductory / monetary policy statements (press conference pages listed in the calendar), FOMC post-meeting statements (federalreserve.gov), text only, no Q&A. Decision control: ECB deposit facility rate change between *t − 1* and *t + 8* calendar days (decisions take effect the following week); Fed target rate (upper bound from Dec 2008, FRED DFEDTARU / DFEDTAR) change between *t − 1* and *t + 3*. Known limit stated now: asset purchases and forward guidance are not captured by the rate control. | Lexicon fixed before reading any statement; details needed to code the rule. |
| 12 Dec 2026, after the course final test (course repository, commit "Data freeze 12 Dec 2026 and single hold-out test 2023-2026"), before any desk computation on 2023-2026 | **Hold-out protocol.** (i) One switch, `DESK_PERIOD` in `src/desk/period.py`, changes dates only: models, windows, lags and pass marks are unchanged; with the switch on `dev`, every 2010-2022 table is reproduced byte for byte (checked on 12 Dec for tools 1a, 1b, 1c, 2a, 2b, 3, 5; tool 4 needs the FRED key and the statement texts, which are on Gaspard's Mac only). (ii) Data frozen at **4 Dec 2026**, the last observation of the panel when this rule was written; nothing after it is read. For 20-day outcomes the last evaluated Friday is the freeze date minus 29 days. (iii) The walk-forward goes on from 2010 with annual refits through 2026 (expanding window, purged as before); statistics are computed on **2023-2026 only**: 1a coverage on Fridays 2023-2026, with conformal quantiles from all earlier out-of-sample errors; 1b Diebold-Mariano tests on 2023-2026 days, event multipliers re-estimated on 2004-2026 (descriptive); 1c CRPS on Fridays 2023-2026, analogues searched among all earlier days; 2b out-of-sample R² on 2023-2026 with annual refits, slope and t on the 2023-2026 Fridays; 3c pooled slope, Driscoll-Kraay t and out-of-sample R² on 2023-2026; 4 tone regression on the 2023-2026 meetings; 2a, 3a, 3b and 5 are descriptive and simply extended to the freeze date. (iv) Same pass marks. Both periods are shown side by side; a tool that passed on 2010-2022 and fails on 2023-2026 is shown as failing on the recent period, and no tool is re-specified after seeing these results. About four years of data give the tests less power than thirteen: a failure with the expected sign is reported as such, not rescued. (v) Run once by `src/desk/holdout.py`, which refuses to run if any hold-out output exists, after a dry run of the same code on 2019-2022. | Rule announced in section 0 ("2023-2026 is evaluated once, after the course final test, with exactly the same code"); details needed to code it, written before the run. |
