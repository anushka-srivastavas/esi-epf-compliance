"""Step 5: due-date tracking for ESI + EPF payments per client, for the
current wage month in the Rules sheet. Statutory due date = the configured
due day (normally the 15th) of the month AFTER the wage month, pushed to the
next day if that date is a Sunday or a listed holiday. Matches against the
payment log (filtered to this wage month) to mark Paid on time / Paid late /
Pending, with days late/left and a simple-interest estimate using each
scheme's own interest rate."""
import datetime

def _is_sunday(d):
    return d.weekday() == 6

def _shift_due_date(due, holiday_dates):
    while _is_sunday(due) or due in holiday_dates:
        due = due + datetime.timedelta(days=1)
    return due

def _statutory_due_date(wage_month, due_day, holiday_dates):
    if wage_month.month == 12:
        next_month = datetime.date(wage_month.year + 1, 1, due_day)
    else:
        next_month = datetime.date(wage_month.year, wage_month.month + 1, due_day)
    return _shift_due_date(next_month, holiday_dates)

def build_due_dates(client_master, payments, holidays, rules):
    wage_month = rules["wage_month"].date() if hasattr(rules["wage_month"], "date") else rules["wage_month"]
    as_of = rules["as_of_date"].date() if hasattr(rules["as_of_date"], "date") else rules["as_of_date"]
    due_day = rules.get("statutory_due_day", 15)
    holiday_dates = set(holidays["Date"].dt.date) if "Date" in holidays.columns else set()

    interest_rates = {"ESI": rules.get("esi_interest_rate", 0.12),
                       "EPF": rules.get("epf_interest_rate", 0.12)}

    due_date = _statutory_due_date(wage_month, due_day, holiday_dates)

    pay = payments.copy()
    pay["Wage Month"] = pay["Wage Month"].dt.date if hasattr(pay["Wage Month"], "dt") else pay["Wage Month"]

    rows = []
    for _, c in client_master.iterrows():
        cid = c["Client_ID"]
        for scheme in ["ESI", "EPF"]:
            match = pay[(pay["Client ID"] == cid) & (pay["Scheme"] == scheme) &
                        (pay["Wage Month"] == wage_month)]

            interest_rate = interest_rates[scheme]

            if len(match) > 0:
                paid_date = match.iloc[0]["Payment Date"]
                paid_date = paid_date.date() if hasattr(paid_date, "date") else paid_date
                amount = match.iloc[0]["Amount Paid (Rs)"]
                if paid_date <= due_date:
                    status = "Paid on time"
                    days_late = 0
                else:
                    status = "Paid late"
                    days_late = (paid_date - due_date).days
                days_left = None
                interest = 0 if days_late == 0 else round(amount * interest_rate * days_late / 365, 2)
            else:
                amount = None
                if as_of <= due_date:
                    status = "Pending"
                    days_late = 0
                    days_left = (due_date - as_of).days
                    interest = 0
                else:
                    status = "OVERDUE"
                    days_late = (as_of - due_date).days
                    days_left = None
                    interest = None  # no payable amount known yet to base interest on

            rows.append({
                "Client ID": cid, "Client Name": c["Client_Name"], "Scheme": scheme,
                "Wage Month": wage_month.strftime("%b-%Y"), "Due Date": due_date,
                "Status": status, "Days Late": days_late, "Days Left": days_left,
                "Amount Paid (Rs)": amount, "Est. Interest (if late)": interest,
            })

    return rows

if __name__ == "__main__":
    import pandas as pd
    from src.load import load_data
    rules, client_master, employees, holidays, payments = load_data()
    rows = build_due_dates(client_master, payments, holidays, rules)
    df = pd.DataFrame(rows)
    print(df.to_string())
