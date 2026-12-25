# The Next QR Code: should a UPI app add merchants or users?

**[Live dashboard](https://japneetkaur-17.github.io/upi-acceptance-gap/)** · SQL · Python · Excel · Power BI

A payments company with a fixed field budget can sign up more shops or get more people paying. Teams often justify the first with "payments per merchant". I tested that logic on 744 Indian districts and found it overstates what a new merchant adds.

![Average and next merchant](reports/figures/average_vs_next.png)

## What I found

- **The average misleads.** There are 782 payments per registered merchant each quarter, but one *more* merchant is linked to only 73 extra payments (95% range 35 to 125). A second method, using shop payments only, gives 254 against an average of 502.
- **Coverage stopped being the obvious constraint.** Merchants per 1,000 users fell from 80 in late 2022 to 71 in September 2026. Over the same time, payments per user roughly doubled. Of 737 districts with three years of data, 454 lost merchant density, and usage rose in every one.
- **Low usage doesn't fix itself.** Districts well below their state's median typically closed none of the gap in a year.
- **The opportunity is concentrated.** 150 districts have merchants but low usage. Twenty of them hold 61% of that gap.

## What I recommend

| If one merchant sign-up costs... | Then |
|---|---|
| under 1.5× a new user | Sign up merchants |
| 1.5× to 5.2× a new user | The methods disagree, so run the pilot first |
| over 5.2× a new user | Gain users |

The pilot: pair 30 sets of similar districts, pick one of each pair at random for an activation campaign, and compare after a year. Based on last year's variation, it could detect a lift of about 4.5%.

**Why now:** NPCI has notified a scheme that will help pay for QR codes and soundboxes at small merchants ([Inc42, 2026](https://inc42.com/?p=582846)). Where those go is a live budget question.

**Size of the prize:** closing the whole gap in those 150 districts would add 2.2% to quarterly payments. A more realistic pace, based on the fastest-improving quarter of districts, is about 0.2% a year.

## How it works

```
PhonePe Pulse JSON (~5,000 files)
  -> extract.py    tidy CSVs
  -> build.py      DuckDB star schema, 6 data-quality tests, metric views (sql/)
  -> analyse.py    regression, robustness tests, pilot sizing
  -> dashboard.py  interactive dashboard and charts
  -> excel.py      decision model with live formulas
```

| Folder | Contents |
|---|---|
| `sql/` | Schema, quality tests, metric layer, 7 business questions (window functions, CTEs, Pareto, cohort movement) |
| `src/` | Python pipeline |
| `notebooks/` | Short walk-through |
| `reports/` | `decision_model.xlsx` and charts |
| `powerbi/` | `UPI Growth.pbip` report (3 pages, 19 core DAX measures), its data, and a guide |
| `docs/` | Dashboard for GitHub Pages |

## Run it

```bash
pip install -r requirements.txt
python run_all.py
```

It needs Python 3.12 or newer and Git. The first run downloads about 60 MB, pinned to the exact data release used here.

To open the Power BI report, see [`powerbi/GUIDE.md`](powerbi/GUIDE.md). It needs Power BI Desktop on Windows.

## Method

**Main model.** For each district I took the change from Q3 2023 to Q3 2026 and regressed log growth in payments on log growth in users and merchants, with state effects and errors clustered by state. A 1% rise in merchants goes with a 0.09% rise in payments; for users it is 0.89%. Multiplying each by its average gives the value of the "next" merchant or user.

**Second method.** Shop payments are published only by state, so I repeated the test on 30 states. The merchant figure rises to 0.51%. I left out Manipur, where the internet was shut down in the starting quarter. Including it raises the figure to 1.14%, which shows how fragile a 30-row test is.

**Plays.** Each district is compared with the median of its own state, because language, income and rival apps differ between states.

## What this can't tell you

- **It is not proof of cause.** A placebo test, which should give zero, gives -0.12: districts that grew slowly before 2023 gained more merchants later. That is why I recommend a pilot.
- **It is one app.** Low PhonePe usage can mean a rival is stronger locally, which is likely in Mumbai.
- **Merchants are counted once registered,** even if they are no longer active. This may make the merchant effect look smaller than it is.
- **The register was corrected in early 2023,** so part of the fall from the 2022 peak is a data change. The main model starts after that.
- **No costs are included.** The Excel and dashboard costs are placeholders to replace.

## Data and licence

Data: [PhonePe Pulse](https://github.com/PhonePe/pulse), release of 30 November 2026, under CDLA-Permissive-2.0 (see `DATA_LICENSE`). Code: MIT. This is an independent student project, not affiliated with PhonePe.

**Japneet Kaur** · [LinkedIn](https://linkedin.com/in/japneet-kaur-3b3252313) · [GitHub](https://github.com/japneetkaur-17)
