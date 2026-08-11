"""
nl_to_sql.py
-------------
Phase 2-3. Ties it together: question -> LLM writes SQL -> guardrail checks
it -> execute read-only against DuckDB -> LLM explains the actual result.

Requires your own Anthropic API key:
    export ANTHROPIC_API_KEY="sk-ant-..."

Run:
    python3 src/nl_to_sql.py "top 5 rated restaurants in Indiranagar"
"""

import sys
import os
import duckdb
import anthropic

from sql_prompt import SYSTEM_PROMPT, build_messages
from sql_guardrails import validate_and_prepare

DB_PATH = "zomato.duckdb"
MODEL = "claude-sonnet-5"  # good cost/quality balance for SQL generation + explanation


def generate_sql(question: str, client: anthropic.Anthropic) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=300,
        system=SYSTEM_PROMPT,
        messages=build_messages(question),
    )
    return response.content[0].text.strip()


def run_query(safe_sql: str) -> "duckdb.DuckDBPyRelation":
    # read_only=True is a second, independent layer of defense on top of the
    # guardrail's AST check -- even if a bad query somehow got past
    # validation, the connection itself physically cannot write.
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        return con.execute(safe_sql).fetchdf()
    finally:
        con.close()


def explain_result(question: str, sql: str, result_df, client: anthropic.Anthropic) -> str:
    if result_df.empty:
        return "The query ran successfully but returned no rows -- there's no data matching that question."

    prompt = (
        f"A user asked: \"{question}\"\n"
        f"This SQL was run: {sql}\n"
        f"It returned this data:\n{result_df.to_string(index=False)}\n\n"
        "In 2-3 plain-English sentences, explain what this result shows. "
        "Only state facts that are directly visible in the data above -- do not "
        "infer causes or add information that isn't in the table."
    )
    response = client.messages.create(
        model=MODEL,
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text.strip()


def ask(question: str, client: anthropic.Anthropic = None) -> dict:
    """Full pipeline. Returns a dict with the question, generated SQL,
    guardrail outcome, result dataframe (if any), and explanation."""
    client = client or anthropic.Anthropic()

    raw_sql = generate_sql(question, client)

    if raw_sql.strip() == "NOT_ANSWERABLE":
        return {"question": question, "answerable": False}

    guardrail = validate_and_prepare(raw_sql)
    if not guardrail.is_safe:
        return {
            "question": question, "answerable": True, "blocked": True,
            "raw_sql": raw_sql, "block_reason": guardrail.reason,
        }

    result_df = run_query(guardrail.safe_sql)
    explanation = explain_result(question, guardrail.safe_sql, result_df, client)

    return {
        "question": question, "answerable": True, "blocked": False,
        "raw_sql": raw_sql, "safe_sql": guardrail.safe_sql,
        "result": result_df, "explanation": explanation,
    }


if __name__ == "__main__":
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Set ANTHROPIC_API_KEY first: export ANTHROPIC_API_KEY='sk-ant-...'")
        sys.exit(1)

    question = " ".join(sys.argv[1:]) or "top 5 rated restaurants in Indiranagar"
    result = ask(question)

    print(f"Q: {result['question']}\n")
    if not result["answerable"]:
        print("Model determined this is out of scope for the schema.")
    elif result["blocked"]:
        print(f"BLOCKED by guardrail: {result['block_reason']}")
        print(f"Raw SQL the model produced: {result['raw_sql']}")
    else:
        print(f"SQL: {result['safe_sql']}\n")
        print(result["result"])
        print(f"\nExplanation: {result['explanation']}")
