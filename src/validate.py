"""Step 2: validate each employee row against UAN format, duplicates, ESI IP
presence, days consistency, gross consistency, and gross variance vs last
month. Produces Status OK / REVIEW / HOLD with remarks and action, matching
the 12.01_Output sheet."""
import pandas as pd

def _is_valid_uan(uan):
    s = str(uan).strip()
    return s.isdigit() and len(s) == 12

def validate_employees(employees, rules):
    df = employees.copy()
    variance_threshold = rules["gross_variance_threshold"]
    esi_wage_limit = rules["esi_wage_limit"]

    uan_counts = df["UAN"].astype(str).value_counts()

    rows = []
    for _, r in df.iterrows():
        uan = str(r["UAN"]).strip()
        uan_check = "OK" if _is_valid_uan(uan) else "INVALID"
        dup_check = "DUPLICATE" if uan_counts.get(uan, 0) > 1 else "OK"

        monthly_gross_rate = float(r["Monthly Gross Rate (full month)"])
        esi_ip = r.get("ESI IP No")
        ip_present = pd.notna(esi_ip) and str(esi_ip).strip() != ""
        if monthly_gross_rate > esi_wage_limit:
            ip_check = "N/A (above limit)"
        else:
            ip_check = "OK" if ip_present else "MISSING/INVALID"

        days_in_month = float(r["Days in Month"])
        days_paid = float(r["Days Paid"])
        lop_days = float(r["LOP Days"])
        days_check = "OK" if abs((days_paid + lop_days) - days_in_month) < 0.01 else "MISMATCH"

        basic = float(r["Basic (earned)"])
        da = float(r["DA (earned)"])
        hra = float(r["HRA (earned)"])
        other = float(r["Other Allow (earned)"])
        gross_submitted = float(r["Gross Wages (as submitted)"])
        components_sum = basic + da + hra + other
        gross_check = "OK" if abs(components_sum - gross_submitted) < 0.01 else "MISMATCH"

        prior_gross = float(r["Prior Month Gross"])
        if prior_gross > 0:
            variance = (gross_submitted - prior_gross) / prior_gross
        else:
            variance = 0.0
        variance_check = "REVIEW" if abs(variance) > variance_threshold else "OK"

        hard_errors = []
        if uan_check != "OK":
            hard_errors.append("UAN invalid.")
        if dup_check != "OK":
            hard_errors.append("Duplicate UAN.")
        if ip_check == "MISSING/INVALID":
            hard_errors.append("ESI IP missing/invalid.")
        if days_check != "OK":
            hard_errors.append("Days paid + LOP <> days in month.")
        if gross_check != "OK":
            hard_errors.append("Gross <> sum of components.")

        if hard_errors:
            status = "HOLD"
            remarks = " ".join(hard_errors)
            action = "Query sent to client; excluded from files"
        elif variance_check == "REVIEW":
            status = "REVIEW"
            remarks = f"Gross moved {variance*100:.0f}% vs last month."
            action = "Checker to confirm; included"
        else:
            status = "OK"
            remarks = "-"
            action = "Cleared"

        rows.append({
            "Client ID": r["Client ID"], "Emp Code": r["Emp Code"], "Employee Name": r["Employee Name"],
            "UAN Check": uan_check, "Duplicate UAN": dup_check, "ESI IP Check": ip_check,
            "Days Check": days_check, "Gross Check": gross_check,
            "Gross Variance vs Last Month": variance, "Variance Check": variance_check,
            "Status": status, "Remarks": remarks, "Action": action,
        })

    return pd.DataFrame(rows)

if __name__ == "__main__":
    from src.load import load_data
    rules, client_master, employees, holidays, payments = load_data()
    result = validate_employees(employees, rules)
    print(result.to_string())
    print("\nStatus counts:")
    print(result["Status"].value_counts())
