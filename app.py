import streamlit as st
import pandas as pd
import tempfile, os

from src.load import load_data
from src.validate import validate_employees
from src.epf import build_epf_ecr
from src.esi import build_esi_file
from src.due_dates import build_due_dates
from src.db import save_to_db
from src.chat import ask

st.set_page_config(page_title="ESI & EPF Payroll Compliance", layout="wide")
st.title("ESI & EPF Payroll Compliance")

uploaded = st.file_uploader("Upload the ESI/EPF Payroll Compliance input file (.xlsx)", type=["xlsx"])

if uploaded:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        tmp.write(uploaded.getbuffer())
        tmp_path = tmp.name

    rules, client_master, employees, holidays, payments = load_data(tmp_path)
    validation = validate_employees(employees, rules)
    epf_df, epf_summary = build_epf_ecr(employees, validation, rules, client_master)
    esi_df, esi_summary = build_esi_file(employees, validation, rules, client_master)
    due_rows = build_due_dates(client_master, payments, holidays, rules)
    due_df = pd.DataFrame(due_rows)

    emp_with_status = employees.reset_index(drop=True).copy()
    emp_with_status["Status"] = validation["Status"].values
    emp_with_status["Remarks"] = validation["Remarks"].values

    os.makedirs("outputs", exist_ok=True)
    save_to_db(emp_with_status, epf_df, epf_summary, esi_df, esi_summary, due_df)

    ok_count = (validation["Status"] == "OK").sum()
    hold_count = (validation["Status"] == "HOLD").sum()
    review_count = (validation["Status"] == "REVIEW").sum()

    col1, col2, col3 = st.columns(3)
    col1.metric("OK", int(ok_count))
    col2.metric("HOLD", int(hold_count))
    col3.metric("REVIEW", int(review_count))

    tab1, tab2, tab3, tab4 = st.tabs(["Validation", "EPF", "ESI", "Due Dates"])

    with tab1:
        st.dataframe(emp_with_status, width="stretch")

    with tab2:
        st.subheader("EPF Contribution File")
        st.dataframe(epf_df, width="stretch")
        st.subheader("EPF Client Summary")
        st.dataframe(epf_summary, width="stretch")

    with tab3:
        st.subheader("ESI Contribution File")
        st.dataframe(esi_df, width="stretch")
        st.subheader("ESI Client Summary")
        st.dataframe(esi_summary, width="stretch")

    with tab4:
        st.dataframe(due_df, width="stretch")

    report_path = tmp_path.replace(".xlsx", "_report.xlsx")
    with pd.ExcelWriter(report_path, engine="openpyxl") as writer:
        emp_with_status.to_excel(writer, sheet_name="Validation", index=False)
        epf_df.to_excel(writer, sheet_name="EPF_Output", index=False)
        epf_summary.to_excel(writer, sheet_name="EPF_Summary", index=False)
        esi_df.to_excel(writer, sheet_name="ESI_Output", index=False)
        esi_summary.to_excel(writer, sheet_name="ESI_Summary", index=False)
        due_df.to_excel(writer, sheet_name="Due_Dates", index=False)

    with open(report_path, "rb") as f:
        st.download_button(
            "Download full report (.xlsx)",
            data=f.read(),
            file_name="ESI_EPF_Compliance_Report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    st.divider()
    st.header("Chat with Data")
    st.caption("Ask a question in plain English about this month's compliance data.")

    if "esi_epf_chat_history" not in st.session_state:
        st.session_state.esi_epf_chat_history = []

    with st.form("esi_epf_chat_form", clear_on_submit=True):
        question = st.text_input("Your question", placeholder="e.g. Which clients have employees on HOLD?")
        submitted = st.form_submit_button("Ask")

    if submitted and question:
        with st.spinner("Thinking..."):
            answer = ask(question)
        st.session_state.esi_epf_chat_history.insert(0, (question, answer))

    for q, a in st.session_state.esi_epf_chat_history:
        st.markdown(f"**You:** {q}")
        st.markdown(f"**Answer:** {a}")
        st.markdown("---")
else:
    st.info("Upload the input Excel file to run the compliance check.")
