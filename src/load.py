"""Step 1: read the ESI/EPF input workbook - the scattered Rules sheet,
the client master embedded in it, the employee data, and the holiday +
payment log from 12.09_Input."""
import openpyxl
import pandas as pd

INPUT_FILE = "data/ESI EPF Payroll Compliance INPUT Data.xlsx"

# Row numbers below are fixed, confirmed against the actual workbook layout.
RULES_ROWS = {
    4:  "wage_month",
    5:  "days_in_month",
    6:  "statutory_due_day",
    9:  "epf_wage_ceiling",
    10: "epf_employee_share",
    11: "eps_rate_employer",
    12: "eps_wage_ceiling",
    13: "epf_admin_charge_rate",
    14: "admin_charge_minimum",
    15: "edli_contribution_rate",
    16: "edli_wage_ceiling",
    19: "esi_wage_limit",
    20: "esi_employee_share",
    21: "esi_employer_share",
    22: "daily_wage_exemption",
    25: "gross_variance_threshold",
    28: "epf_interest_rate",
    29: "esi_interest_rate",
    30: "as_of_date",
}

def load_rules(path=INPUT_FILE):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb["Rules"]
    rules = {}
    for row_num, key in RULES_ROWS.items():
        value = ws.cell(row=row_num, column=2).value
        rules[key] = value
    return rules

def load_client_master(path=INPUT_FILE):
    # Header on row 33, data rows 34-36.
    df = pd.read_excel(path, sheet_name="Rules", header=32, nrows=3)
    df = df.iloc[:, :5]
    df.columns = ["Client_ID", "Client_Name", "City", "EPF_Establishment_Code", "ESIC_Code"]
    return df

def load_employees(path=INPUT_FILE):
    # Header on row 4, 36 employee rows starting row 5.
    df = pd.read_excel(path, sheet_name="12.01_Input", header=3, nrows=36)
    df = df.loc[:, ~df.columns.str.contains("^Unnamed")]
    return df

def load_holidays(path=INPUT_FILE):
    # Header on row 4, 2 holiday rows starting row 5.
    df = pd.read_excel(path, sheet_name="12.09_Input", header=3, nrows=2)
    df = df.iloc[:, :2]
    df.columns = ["Holiday_Date", "Holiday"]
    return df

def load_payments(path=INPUT_FILE):
    # Header on row 12, data rows 13 onward (blank rows up to row 24 allowed for future entries).
    df = pd.read_excel(path, sheet_name="12.09_Input", header=11, nrows=12)
    df = df.dropna(subset=["Client ID"])
    return df

def load_data(path=INPUT_FILE):
    rules = load_rules(path)
    client_master = load_client_master(path)
    employees = load_employees(path)
    holidays = load_holidays(path)
    payments = load_payments(path)
    return rules, client_master, employees, holidays, payments

if __name__ == "__main__":
    rules, client_master, employees, holidays, payments = load_data()
    print("Rules:")
    for k, v in rules.items():
        print(f"  {k}: {v}")
    print(f"\nClient master: {len(client_master)} rows")
    print(client_master)
    print(f"\nEmployees: {len(employees)} rows, columns: {list(employees.columns)}")
    print(f"\nHolidays: {len(holidays)} rows")
    print(holidays)
    print(f"\nPayments: {len(payments)} rows")
    print(payments)
