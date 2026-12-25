"""Step 5. Excel decision model with live formulas."""
import json
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from common import ROOT, PROC

A = "Arial"
HEAD = PatternFill("solid", fgColor="1F3B57")
INPUT = PatternFill("solid", fgColor="FFFF00")


def header(ws, row, labels):
    for i, t in enumerate(labels, 1):
        c = ws.cell(row, i, t)
        c.font, c.fill = Font(name=A, bold=True, color="FFFFFF"), HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center")


def main():
    r = json.loads((PROC / "results.json").read_text())
    d = pd.read_csv(PROC / "district_latest.csv").sort_values("usage_gap_txns", ascending=False)
    wb = Workbook()

    ws = wb.active; ws.title = "Decision"
    rows = [
        ("Merchants or users: where should the budget go?", None, None),
        ("Change the yellow cells. Everything else recalculates.", None, None), (None, None, None),
        ("Inputs", "Value", "Source"),
        ("Budget (₹)", 10000000, "Placeholder - enter your own"),
        ("Cost to sign up one merchant (₹)", 300, "Placeholder - not a real company cost"),
        ("Cost to gain one user (₹)", 100, "Placeholder - not a real company cost"),
        ("District method: extra payments per new merchant", r["marginal_txns_per_merchant"], "All payments, 737 districts (results.json)"),
        ("District method: extra payments per new user", r["marginal_txns_per_user"], "All payments, 737 districts (results.json)"),
        ("State method: extra shop payments per new merchant", r["state_method"]["marginal_per_merchant"], "Shop payments only, 30 states (results.json)"),
        ("State method: extra shop payments per new user", r["state_method"]["marginal_per_user"], "Shop payments only, 30 states (results.json)"),
        (None, None, None), ("Results", "Value", "How it is worked out"),
        ("Merchants the budget buys", "=B5/B6", "Budget / cost per merchant"),
        ("Users the budget buys", "=B5/B7", "Budget / cost per user"),
        ("Your cost ratio (merchant / user)", "=B6/B7", "Compare with the two break-even ratios"),
        ("Break-even ratio, district method", "=B8/B9", "Users win above this"),
        ("Break-even ratio, state method", "=B10/B11", "Users win above this"),
        ("Extra payments through merchants, district method", "=B14*B8", "Per quarter"),
        ("Extra payments through users, district method", "=B15*B9", "Per quarter"),
        ("Extra payments through merchants, state method", "=B14*B10", "Per quarter, shop payments only"),
        ("Extra payments through users, state method", "=B15*B11", "Per quarter, shop payments only"),
        ("Decision", '=IF(B16<MIN(B17,B18),"Sign up merchants",IF(B16>MAX(B17,B18),"Gain users","Methods disagree - run the pilot"))', "Only decides when both methods agree"),
    ]
    for i, vals in enumerate(rows, 1):
        for j, v in enumerate(vals, 1):
            ws.cell(i, j, v).font = Font(name=A)
    header(ws, 4, rows[3]); header(ws, 13, rows[12])
    ws["A1"].font = Font(name=A, bold=True, size=14)
    for c in ("B5", "B6", "B7"):
        ws[c].fill = INPUT
    for i in range(5, 12):
        ws[f"B{i}"].font = Font(name=A, color="0000FF")
    ws["A23"].font = ws["B23"].font = Font(name=A, bold=True)
    for i in (5, 6, 7, 8, 9, 10, 11, 14, 15, 19, 20, 21, 22):
        ws[f"B{i}"].number_format = "#,##0"
    for i in (16, 17, 18):
        ws[f"B{i}"].number_format = "0.0x"
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width, ws.column_dimensions["C"].width = 56, 34, 50

    w = wb.create_sheet("Districts")
    header(w, 1, ["State", "District", "Registered users", "Registered merchants", "Payments (quarter)", "Payments per user",
                  "Merchants per 1,000 users", "State median payments per user", "State median merchants per 1,000", "Peer districts",
                  "Gap to state median (payments)", "Play"])
    for i, x in enumerate(d.itertuples(), 2):
        w.append([x.state, x.district, x.registered_users, x.registered_merchants, x.txn_count, f"=E{i}/C{i}", f"=D{i}/C{i}*1000",
                  x.state_txns_per_user, x.state_merchant_density, x.peers, f"=MAX(H{i}-F{i},0)*C{i}",
                  f'=IF(J{i}<8,"Too few peers",IF(F{i}<H{i},IF(G{i}>=I{i},"Activate users","Test merchants first"),IF(G{i}<I{i},"Watch capacity","Maintain")))'])
        for c in w[i]:
            c.font = Font(name=A, size=10)
            c.number_format = "0.0" if c.column in (6, 7, 8, 9) else "#,##0"
    n = len(d) + 1
    for i in range(1, 13):
        w.column_dimensions[get_column_letter(i)].width = 20
    w.row_dimensions[1].height = 32
    w.freeze_panes, w.auto_filter.ref = "C2", f"A1:L{n}"

    s = wb.create_sheet("Summary")
    header(s, 1, ["Play", "Districts", "Registered users", "Gap (payments per quarter)", "Share of gap"])
    for i, p in enumerate(["Activate users", "Test merchants first", "Watch capacity", "Maintain", "Too few peers"], 2):
        s.append([p, f"=COUNTIF(Districts!$L$2:$L${n},A{i})", f"=SUMIFS(Districts!$C$2:$C${n},Districts!$L$2:$L${n},A{i})",
                  f"=SUMIFS(Districts!$K$2:$K${n},Districts!$L$2:$L${n},A{i})", f"=D{i}/$D$7"])
    s.append(["Total", "=SUM(B2:B6)", "=SUM(C2:C6)", "=SUM(D2:D6)", "=SUM(E2:E6)"])
    for row in s.iter_rows(min_row=2, max_row=7):
        for c in row:
            c.font = Font(name=A, bold=c.row == 7)
            c.number_format = "0.0%" if c.column == 5 else "#,##0"
    for c in "ABCDE":
        s.column_dimensions[c].width = 28
    s["A9"] = "Data: PhonePe Pulse, Q3 2026 (release of 30 Nov 2026), CDLA-Permissive-2.0"
    s["A9"].font = Font(name=A, italic=True)
    (ROOT / "reports").mkdir(exist_ok=True)
    wb.save(ROOT / "reports" / "decision_model.xlsx")


if __name__ == "__main__":
    main()
