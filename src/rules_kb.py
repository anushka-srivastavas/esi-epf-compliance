"""Step 8: plain-language knowledge base of the ESI/EPF business rules, so
the AI chat can explain *why* a number is what it is, not just read it off
a table. Handed to the chat alongside the data snapshot."""

RULES_TEXT = """
ESI & EPF PAYROLL COMPLIANCE — BUSINESS RULES

VALIDATION (per employee, before any contribution is calculated):
- UAN (Universal Account Number) must be exactly 12 digits. Anything else is flagged.
- Duplicate UAN within the same file is flagged.
- If ESI IP Number is missing but the employee's Monthly Gross Rate is within the
  ESI wage limit, that's flagged (they should have an IP number).
- Days Paid vs Days in Month must be consistent (no negative or impossible values).
- Gross Wages should roughly match Basic + DA + HRA + Other Allowances.
- If Gross Wages changed by more than 25% from the prior month, it's flagged for
  review (could be a genuine raise, bonus, or a data entry error).
- Status is one of: OK (no issues), HOLD (a hard problem — invalid UAN, duplicate
  UAN, missing required ESI info — this employee is excluded from this month's
  contribution calculations until fixed), REVIEW (a softer flag, like the 25%
  gross variance — included in calculations but worth a second look).

EPF (Employee Provident Fund) — retirement savings:
- Employee contributes 12% of (Basic + DA), capped at a wage ceiling of Rs 15,000
  unless the employee's "PF on Actual Wage" flag is Y (then no cap).
- Employer contributes a matching amount, split into two parts:
  - EPS (Employee Pension Scheme): 8.33% of wages, always capped at Rs 15,000
    regardless of the actual-wage flag.
  - EPF-EPS Diff: the rest of the employer's matching share (employee share minus
    the EPS portion).
- EDLI (Employees' Deposit Linked Insurance): employer pays 0.5% of wages, same
  Rs 15,000 cap.
- Admin charges: 0.5% of total EPF wages, with a minimum of Rs 500 per client
  per month even if 0.5% works out to less.
- HOLD employees are excluded entirely from this month's EPF file.

ESI (Employee State Insurance) — health insurance:
- Only applies if Monthly Gross Rate is Rs 21,000 or below. Employees earning
  more are "not covered" and don't appear in the ESI file at all.
- Employee pays 0.75% of wages, rounded UP to the next rupee — but this is
  waived completely (employee pays nothing) if their average daily wage is
  Rs 176 or below.
- Employer always pays 3.25% of wages, rounded UP, regardless of the employee's
  waiver above.
- An employee with zero days worked in the month gets Reason Code 1 ("On Leave")
  and no contribution is calculated for them that month.
- HOLD employees are excluded entirely from this month's ESI file.

DUE DATES & INTEREST:
- Statutory due date for both ESI and EPF is the 15th of the month AFTER the
  wage month (e.g. November wages are due by 15th December).
- If the 15th falls on a Sunday or a listed holiday, the due date shifts to the
  next day.
- A payment is "Paid on time" if paid on or before the due date, "Paid late" if
  after, and "Pending" if not yet paid and the due date hasn't passed. If the
  due date has passed with no payment, it's "OVERDUE".
- Late payments accrue simple interest, estimated as: amount x 12% per year x
  (days late / 365). ESI and EPF each have their own configured interest rate
  (both currently 12% p.a. in this client's rules, but they're tracked separately
  since they could differ).

WHY TWO SEPARATE SCHEMES: ESI and EPF are different government schemes with
different purposes (health insurance vs retirement savings) and are filed and
paid separately, even though both come out of the same payroll run.
"""
