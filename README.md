# CorrCast Emerging Market Price Parity Index

This Excel-to-Python study uses the overnight gap in EEM to choose between EEM, inverse ETF EUM and cash. It tests two questions. How much did the monthly loss rule reduce drawdown? How dependent were returns on trading at the opening price?

![Growth of 100 before and after illustrative trading costs compared with EEM](costs.svg)

## Historical replay

January 2, 2008 through June 30, 2020. The strategy starts at 100, with the first decision on January 7. Compounded annual growth uses elapsed calendar days. The reference is EEM's unadjusted closing price series, excluding dividends.

| Simulation | Ending index | CAGR | Maximum drawdown |
| --- | ---: | ---: | ---: |
| Original workbook | 2,014.54 | 27.17% | −20.76% |
| Without monthly filter | 2,141.27 | 27.80% | −27.16% |
| Alternative month reset | 2,149.60 | 27.84% | −19.83% |
| One-session delay | 104.48 | 0.35% | −55.53% |
| Passive EEM | 81.16 | −1.66% | −64.69% |

The original monthly filter removed 44 trades and reduced maximum drawdown by 6.40 percentage points. Annualized growth fell about 0.62 percentage points based on unrounded values. The strategy gained 184.39% in 2008 and lost 18.22% in the first six months of 2020. Its worst drawdown occurred on May 14, 2020.

## From overnight gap to daily exposure

1. Divide today's EEM open by yesterday's EEM close and subtract one. Calculate two-, three- and four-session averages of those gaps.
2. Compare the sample standard deviations of the two- and three-session averages over the last four rows. If the two-session average varies more, select it. Otherwise select the four-session average.
3. A nonpositive selected average chooses EUM. A positive average chooses EEM only when today's gap exceeds its four-session average. Otherwise stay in cash.
4. Apply the monthly risk rule. Use the selected ETF's actual open-to-close price change and exit at the close. EUM returns come from its own prices. No position is carried overnight.

Across 3,143 decision dates, the original model selected EEM 1,006 times, EUM 1,450 times and cash 687 times after filtering. The first score is blank in Excel and selects EUM. The replay preserves the shorter initial averaging windows.

## Two implementation findings

**The monthly rule can resume trading.** It uses a running sum of unfiltered hypothetical returns. If yesterday's sum is strictly below −5%, the strategy sits out today. The tracker keeps updating while the strategy is flat. The first session of each new month resets the tracker to zero, omitting that session's return, and the previous month's ending value can block the new month's first trade. The alternative reset counts the first return and checks only prior returns from the current month. This is an in-sample sensitivity test.

**The opening price does two jobs.** The model needs the EEM open to select a position and assumes a fill at that same open in EEM or EUM. Daily bars cannot establish that execution. Shifting the full decision by one session shows timing dependence. It cannot estimate the price available a few seconds after the open.

| Assumed round-trip cost per invested day | Ending index | CAGR | Maximum drawdown |
| --- | ---: | ---: | ---: |
| 0 bp | 2,014.54 | 27.17% | −20.76% |
| 5 bp | 590.66 | 15.28% | −28.89% |
| 10 bp | 173.07 | 4.49% | −56.61% |
| 20 bp | 14.83 | −14.17% | −93.45% |

Each cost is deducted from the daily return on 2,456 invested dates. The original signal and risk tracker remain fixed. These are hypothetical costs. The historical study does not establish live returns or independently verify corporate actions, opening liquidity or the price feeds. A follow-up test should use timestamped executable quotes and an untouched period after June 2020.

## Reproduce the study

Download [parity.py](parity.py). With Python 3.10 or later run

```bash
python -m pip install numpy pandas matplotlib openpyxl XlsxWriter
python parity.py
```

The default run uses deterministic synthetic data. For a CSV run `python parity.py prices.csv` with ascending unique dates and headers `Date,EEM open,EEM close,EUM open,EUM close`. Provide positive prices on shared sessions.

To audit the original workbook, pass the quoted local XLSX path instead. This reads the EEM Data and EUM Data sheets. The replay matched all 3,143 decision codes, raw returns, risk tracker values and filtered returns against the saved CorrCast Index sheet. It also checked both cumulative paths. The original workbook and price feeds remain private.

Each run replaces **Parity_Review.xlsx**, **parity.png** and **daily.csv**. In the daily output Signal is the choice before filtering and Held is the final exposure. The codes are 1 for EEM, −1 for EUM and 0 for cash.
