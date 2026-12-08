"""Step 4: build the ESI contribution file for covered, validated employees
(monthly gross rate <= ESI wage limit, not HOLD), plus the per-client ESI
challan summary, matching 12.03_Output and 12.03_Summary."""
import math
import pandas as pd

def _round_up(x):
    return math.ceil(x)

def build_esi_file(employees, validation, rules, client_master):
    emp = employees.reset_index(drop=True).copy()
    val = validation.reset_index(drop=True).copy()
    emp["Status"] = val["Status"]
    emp["Src Row"] = emp.index + 5

    esi_wage_limit = rules["esi_wage_limit"]
    ee_rate = rules["esi_employee_share"]
    er_rate = rules["esi_employer_share"]
    daily_wage_exemption = rules["daily_wage_exemption"]

    for col in ["Gross Wages (as submitted)", "Days Paid", "Monthly Gross Rate (full month)"]:
        emp[col] = pd.to_numeric(emp[col], errors="coerce").fillna(0)

    not_held = emp[emp["Status"] != "HOLD"].copy()
    covered = not_held[not_held["Monthly Gross Rate (full month)"] <= esi_wage_limit].copy()
    not_covered_count = (not_held["Monthly Gross Rate (full month)"] > esi_wage_limit).sum()

    rows = []
    for _, r in covered.iterrows():
        days_worked = r["Days Paid"]
        wages = r["Gross Wages (as submitted)"]

        if days_worked <= 0:
            reason_code = 1
            ee_share = None
            er_share = None
            total = None
        else:
            reason_code = 0
            avg_daily_wage = wages / days_worked
            ee_share = 0 if avg_daily_wage <= daily_wage_exemption else _round_up(wages * ee_rate)
            er_share = _round_up(wages * er_rate)
            total = ee_share + er_share

        rows.append({
            "Client ID": r["Client ID"], "Emp Code": r["Emp Code"], "Src Row": r["Src Row"],
            "IP Number": r["ESI IP No"], "IP Name": r["Employee Name"],
            "No. of Days Worked": int(days_worked), "Total Monthly Wages": wages,
            "Reason Code for Zero Days": reason_code, "Last Working Day": None,
            "Employee Share (0.75%)": ee_share, "Employer Share (3.25%)": er_share,
            "Total Contribution": total,
        })

    esi_df = pd.DataFrame(rows)

    summary_rows = []
    for _, c in client_master.iterrows():
        cid = c["Client_ID"]
        cdf = esi_df[esi_df["Client ID"] == cid]
        held = (emp[(emp["Client ID"] == cid) & (emp["Status"] == "HOLD")]).shape[0]
        not_covered = (not_held[(not_held["Client ID"] == cid) &
                                 (not_held["Monthly Gross Rate (full month)"] > esi_wage_limit)]).shape[0]

        total_wages = cdf["Total Monthly Wages"].sum()
        ee_share_sum = cdf["Employee Share (0.75%)"].fillna(0).sum()
        er_share_sum = cdf["Employer Share (3.25%)"].fillna(0).sum()
        total_payable = ee_share_sum + er_share_sum

        summary_rows.append({
            "Client ID": cid, "Client Name": c["Client_Name"], "ESIC Code": c["ESIC_Code"],
            "IPs in File": len(cdf), "Held (excluded)": held, "Not Covered (> Rs 21,000)": not_covered,
            "Total Wages": total_wages, "Employee Share": ee_share_sum, "Employer Share": er_share_sum,
            "Total Payable": total_payable,
        })

    summary_df = pd.DataFrame(summary_rows)
    return esi_df, summary_df

if __name__ == "__main__":
    from src.load import load_data
    from src.validate import validate_employees
    rules, client_master, employees, holidays, payments = load_data()
    validation = validate_employees(employees, rules)
    esi_df, summary_df = build_esi_file(employees, validation, rules, client_master)
    print(f"ESI rows: {len(esi_df)}")
    print(esi_df.to_string())
    print("\nSummary:")
    print(summary_df.to_string())
