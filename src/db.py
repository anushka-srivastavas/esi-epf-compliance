"""Step 7: save every stage's output into a local SQLite db so the AI chat
can run SQL against it, and provide a full-table-snapshot of each table as
a safety net (same pattern as the GST/TDS chat feature) so an imperfect or
failed SQL query never results in a wrong or "no data" answer."""
import sqlite3
import pandas as pd

DB_PATH = "outputs/esi_epf.db"

def save_to_db(validation_df, epf_df, epf_summary, esi_df, esi_summary, due_df, db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    validation_df.to_sql("validation", conn, if_exists="replace", index=False)
    epf_df.to_sql("epf_output", conn, if_exists="replace", index=False)
    epf_summary.to_sql("epf_summary", conn, if_exists="replace", index=False)
    esi_df.to_sql("esi_output", conn, if_exists="replace", index=False)
    esi_summary.to_sql("esi_summary", conn, if_exists="replace", index=False)
    due_df.to_sql("due_dates", conn, if_exists="replace", index=False)
    conn.close()

def run_sql(query, db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    try:
        result = pd.read_sql_query(query, conn)
    finally:
        conn.close()
    return result

def get_full_snapshot(db_path=DB_PATH, tables=None, max_rows=60, max_chars=6000):
    """Returns table contents as markdown text, trimmed to stay inside the
    model's token-per-minute limit. Pass tables= to only load the tables
    relevant to the question instead of all six."""
    NL = chr(10)
    conn = sqlite3.connect(db_path)
    all_tables = ["validation", "epf_output", "epf_summary", "esi_output", "esi_summary", "due_dates"]
    use_tables = tables if tables else all_tables
    chunks = []
    for t in use_tables:
        try:
            df = pd.read_sql_query("SELECT * FROM " + t, conn)
            for col in list(df.columns):
                if "ecr text" in col.lower() or "ecr_text" in col.lower():
                    df = df.drop(columns=[col])
            if len(df) > max_rows:
                df = df.head(max_rows)
            chunks.append("### Table: " + t + NL + df.to_markdown(index=False) + NL)
        except Exception as e:
            chunks.append("### Table: " + t + NL + "(could not load: " + str(e) + ")" + NL)
    conn.close()
    text = NL.join(chunks)
    if len(text) > max_chars:
        text = text[:max_chars] + NL + "... (truncated to fit token limit)"
    return text

def get_schema(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cur.fetchall()]
    schema_lines = []
    for t in tables:
        cur.execute(f"PRAGMA table_info({t})")
        cols = [r[1] for r in cur.fetchall()]
        schema_lines.append(f"{t}({', '.join(cols)})")
    conn.close()
    return "\n".join(schema_lines)
