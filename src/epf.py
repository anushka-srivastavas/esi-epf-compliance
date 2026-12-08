"""Step 3: build the EPF ECR rows for validated (OK/REVIEW) employees, plus
the per-client EPF challan summary, matching 12.02_Output and 12.02_Summary."""
import math
import pandas as pd

def _round_half_up(x):
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)

def build_epf_ecr(employees, validation, rules, client_master):
    emp = employees.reset_index(drop=True).copy()
    val = validation.reset_index(drop=True).copy()
    emp["Status"] = val["Status"]
    emp["Src Row"] = emp.index + 5  # data starts row 5 in 12.01_Input

    epf_ceiling = rules["epf_wage_ceiling"]
    eps_ceiling = rules["eps_wage_ceiling"]
    edli_ceiling = rules["edli_wage_ceiling"]
    ee_rate = rules["epf_employee_share"]
    eps_rate = rules["eps_rate_employer"]

    for col in ["Basic (earned)", "DA (earned)", "Gross Wages (as submitted)"]:
        emp[col] = pd.to_numeric(emp[col], errors="coerce").fillna(0)

    included = emp[emp["Status"] != "HOLD"].copy()

    rows = []
    for _, r in included.iterrows():
        basic_da = r["Basic (earned)"] + r["DA (earned)"]
        pf_on_actual = str(r.get("PF on Actual Wage (Y/N)", "N")).strip().upper() == "Y"

        epf_wage = basic_da if pf_on_actual else min(basic_da, epf_ceiling)
        eps_wage = min(basic_da, eps_ceiling)
        edli_wage = min(basic_da, edli_ceiling)

        ee_contri = _round_half_up(epf_wage * ee_rate)
        eps_contri = _round_half_up(eps_wage * eps_rate)
        diff = ee_contri - eps_contri

        ncp_days = r["LOP Days"]
        refund_advances = 0

        ecr_line = "#~#".join(str(v) for v in [
            r["UAN"], r["Employee Name"], int(r["Gross Wages (as submitted)"]),
            int(epf_wage), int(eps_wage), int(edli_wage),
            ee_contri, eps_contri, diff, int(ncp_days), refund_advances,
        ])

        rows.append({
            "Client ID": r["Client ID"], "Emp Code": r["Emp Code"], "Src Row": r["Src Row"],
            "UAN": r["UAN"], "Member Name": r["Employee Name"],
            "Gross Wages": r["Gross Wages (as submitted)"],
            "EPF Wages": epf_wage, "EPS Wages": eps_wage, "EDLI Wages": edli_wage,
            "EPF Contri Remitted (EE 12%)": ee_contri, "EPS Contri Remitted (8.33%)": eps_contri,
            "EPF-EPS Diff (ER 3.67%)": diff, "NCP Days": ncp_days, "Refund of Advances": refund_advances,
            "ECR text line": ecr_line,
        })

    ecr_df = pd.DataFrame(rows)

    # Per-client summary
    admin_rate = rules["epf_admin_charge_rate"]
    admin_min = rules["admin_charge_minimum"]
    edli_rate = rules["edli_contribution_rate"]

    summary_rows = []
    for _, c in client_master.iterrows():
        cid = c["Client_ID"]
        cdf = ecr_df[ecr_df["Client ID"] == cid]
        held = (emp[(emp["Client ID"] == cid) & (emp["Status"] == "HOLD")]).shape[0]

        gross = cdf["Gross Wages"].sum()
        epf_w = cdf["EPF Wages"].sum()
        eps_w = cdf["EPS Wages"].sum()
        edli_w = cdf["EDLI Wages"].sum()
        ee_share = cdf["EPF Contri Remitted (EE 12%)"].sum()
        er_share = cdf["EPF-EPS Diff (ER 3.67%)"].sum()
        acc01 = ee_share + er_share
        acc10 = cdf["EPS Contri Remitted (8.33%)"].sum()
        acc02 = max(_round_half_up(admin_rate * epf_w), admin_min)
        acc21 = _round_half_up(edli_rate * edli_w)
        total_payable = acc01 + acc10 + acc02 + acc21

        summary_rows.append({
            "Client ID": cid, "Client Name": c["Client_Name"], "EPF Est. Code": c["EPF_Establishment_Code"],
            "Members in ECR": len(cdf), "Held (excluded)": held,
            "Gross Wages": gross, "EPF Wages": epf_w, "EPS Wages": eps_w, "EDLI Wages": edli_w,
            "EE Share": ee_share, "ER Share (EPF)": er_share,
            "A/c 01 (EE+ER)": acc01, "A/c 10 (EPS)": acc10, "A/c 02 (Admin)": acc02, "A/c 21 (EDLI)": acc21,
            "Total Payable": total_payable,
        })

    summary_df = pd.DataFrame(summary_rows)
    return ecr_df, summary_df

if __name__ == "__main__":
    from src.load import load_data
    from src.validate import validate_employees
    rules, client_master, employees, holidays, payments = load_data()
    validation = validate_employees(employees, rules)
    ecr_df, summary_df = build_epf_ecr(employees, validation, rules, client_master)
    print(f"ECR rows: {len(ecr_df)}")
    print(ecr_df[["Client ID", "Emp Code", "UAN", "Member Name", "Gross Wages", "EPF Wages",
                  "EPF Contri Remitted (EE 12%)", "EPS Contri Remitted (8.33%)", "EPF-EPS Diff (ER 3.67%)"]].to_string())
    print("\nSummary:")
    print(summary_df.to_string())
