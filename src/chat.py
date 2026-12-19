"""Step 9: AI chat — text-to-SQL with a full-table-snapshot safety net.

Flow:
1. Ask the LLM to write a SQL query against the known schema for the user's question.
2. Try to run that SQL against the SQLite db.
3. If the SQL result is usable (non-empty), answer from that alone - keeps the
   prompt small and inside Groq's free-tier token limits.
4. If the SQL failed or came back empty, fall back to handing the LLM the full
   contents of every table (get_full_snapshot) - so a bad SQL query never
   produces a wrong or "no data" answer.
"""
import os
import re
from groq import Groq

from src.db import run_sql, get_full_snapshot, get_schema
from src.rules_kb import RULES_TEXT

MODEL = "openai/gpt-oss-20b"

def _client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)

def _generate_sql(question, schema):
    client = _client()
    if client is None:
        return None
    prompt = (
        "You write SQLite queries. Here is the schema:\n"
        f"{schema}\n\n"
        "Write ONE SQLite SELECT query that answers this question. Only output the "
        "raw SQL, no explanation, no markdown fences.\n\n"
        f"Question: {question}\nSQL:"
    )
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        sql = resp.choices[0].message.content.strip()
        sql = re.sub(r"^```sql|^```|```$", "", sql, flags=re.MULTILINE).strip()
        return sql
    except Exception:
        return None


TABLE_KEYWORDS = {
    "validation": ["review", "hold", "variance", "uan", "ip number", "ip no", "duplicate", "flag", "status", "validation"],
    "epf_output": ["epf wages", "eps", "edli", "ecr", "epf contri"],
    "epf_summary": ["epf total", "epf payable", "epf challan", "a/c 01", "a/c 10"],
    "esi_output": ["esi", "ip number", "contribution"],
    "esi_summary": ["esi total", "esi payable", "esi challan"],
    "due_dates": ["due", "late", "pending", "interest", "payment", "paid"],
}

def _relevant_tables(question):
    q = question.lower()
    hit = [t for t, kws in TABLE_KEYWORDS.items() if any(k in q for k in kws)]
    return hit or None

def ask(question):
    client = _client()
    if client is None:
        return "AI chat is not configured: set the GROQ_API_KEY environment variable."

    schema = get_schema()
    sql = _generate_sql(question, schema)

    sql_ok = False
    if sql:
        try:
            df = run_sql(sql)
            if not df.empty:
                sql_result_text = "SQL used:\n" + sql + "\n\nResult:\n" + df.to_markdown(index=False)
                sql_ok = True
            else:
                sql_result_text = "SQL used:\n" + sql + "\n\nResult: (empty)"
        except Exception as e:
            sql_result_text = "SQL attempted:\n" + sql + "\n\nSQL failed with error: " + str(e)
    else:
        sql_result_text = "(no SQL could be generated)"

    # Only pull in the full snapshot (expensive) when the SQL attempt
    # did not give a usable answer - this is the safety net, not the default.
    snapshot_section = ""
    if not sql_ok:
        snapshot_section = "\nFULL TABLE SNAPSHOT (ground truth, use this instead):\n" + get_full_snapshot(tables=_relevant_tables(question)) + "\n"

    answer_prompt = (
        "You are answering a question about an ESI & EPF payroll compliance project. "
        "The SQL result below may be missing or wrong - if so, use the full table "
        "snapshot (if provided) instead. Never say \"no data\" if the snapshot "
        "contains the answer. Be concise and specific (use real numbers/names).\n\n"
        "KEY RULES:\n" + RULES_TEXT[:1500] + "\n\n"
        + sql_result_text + "\n"
        + snapshot_section + "\n"
        "QUESTION: " + question + "\n\nANSWER:"
    )

    if len(answer_prompt) > 20000:
        answer_prompt = answer_prompt[:20000] + "\n... (context truncated to fit token limit)"
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": answer_prompt}],
            temperature=0.2,
        )
        answer = resp.choices[0].message.content.strip()
        if answer.lower().startswith("answer:"):
            answer = answer[len("answer:"):].strip()
        return answer
    except Exception as e:
        return f"AI chat error: {e}"
