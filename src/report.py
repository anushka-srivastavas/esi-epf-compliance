"""Step 6: bundle everything (validation, EPF, ESI, due dates) into one
Excel workbook with one sheet per stage, matching the structure of the
original output file the mentor shared."""
import pandas as pd

from src.load import load_data
from src.validate import validate_employees
from src.epf import build_epf_ecr
from src.esi import build_esi_file
from src.due_dates import build_due_dates

def generate_report(output_path="outputs/ESI_EPF_Compliance_Report.xlsx"):
    rules, client_master, employees, holidays, payments = load_data()

    validation = validate_employees(employees, rules)
    epf_df, epf_summary = build_epf_ecr(employees, validation, rules, client_master)
    esi_df, esi_summary = build_esi_file(employees, validation, rules, client_master)
    due_rows = build_due_dates(client_master, payments, holidays, rules)
    due_df = pd.DataFrame(due_rows)

    emp_with_status = employees.reset_index(drop=True).copy()
    emp_with_status["Status"] = validation["Status"].values
    emp_with_status["Reason"] = validation["Remarks"].values

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        emp_with_status.to_excel(writer, sheet_name="Validation", index=False)
        epf_df.to_excel(writer, sheet_name="EPF_Output", index=False)
        epf_summary.to_excel(writer, sheet_name="EPF_Summary", index=False)
        esi_df.to_excel(writer, sheet_name="ESI_Output", index=False)
        esi_summary.to_excel(writer, sheet_name="ESI_Summary", index=False)
        due_df.to_excel(writer, sheet_name="Due_Dates", index=False)

    return output_path

if __name__ == "__main__":
    path = generate_report()
    print(f"Report written to {path}")
