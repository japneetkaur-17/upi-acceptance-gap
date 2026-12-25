# Power BI report

`UPI Growth.pbip` is a Power BI Project: the model and report are saved as text files, so changes show up in Git. It needs Power BI Desktop on Windows, September 2026 or newer.

## Open it
1. Put the project at `C:\upi-acceptance-gap`, so that `C:\upi-acceptance-gap\powerbi\data` exists.
2. Double-click `powerbi\UPI Growth.pbip`.
3. Select **Refresh** on the Home ribbon. A new project file holds no data until you do.

**Project in another folder?** Go to **Home > Transform data > Edit parameters**, set `DataFolder` to your `powerbi\data` folder, then apply and refresh.

## Check the numbers
With no filters on page 1:

| Card | Should show |
|---|---|
| Registered users | 729,384,169 (may be shortened to 729M) |
| Registered merchants | 51,599,984 (or 52M) |
| Payments per user | 55.3 |
| Merchants per 1,000 users | 70.7 |
| Payments per user, change on last year | 10.3% |

Choose **Punjab** and they become 14,864,398, 972,937, 20.9, 65.5 and 11.9%.

On page 2 with no filters: 744 districts, a gap of 1,830.0 million, which is 4.5% of payments. Choose **Activate users**: 150 districts and 898.9 million, which is 16.2% of payments in those districts.

On page 3 with ₹300 and ₹100: ratio 3.0×, break-evens 1.5× and 5.2×, and "Run the pilot".

## Pages
1. **Is coverage the problem?** National or state trend in merchant coverage and usage.
2. **Where to act.** Every district against its own state median, with a ranked table.
3. **Merchant or user?** Set two costs and see which choice the evidence supports.

## Model
A star schema: `fact_district_quarter` in the middle, joined to `dim_district` and `dim_quarter`, many to one. `model_results` holds the regression output and is not joined to anything. `Merchant Cost` and `User Cost` are what-if inputs.

Three choices worth knowing:
- **Users and merchants are running totals.** The measures take the latest quarter in view and never add across quarters.
- **`play` sits on `dim_district`,** so a play slicer filters the payment figures. In a separate joined table, it would not.
- **Number types are read with a fixed locale,** so decimals and dates load the same on any computer.

All measures are listed in `measures.dax`.
