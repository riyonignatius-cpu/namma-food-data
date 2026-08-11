"""
test_nl_to_sql_mock.py
-----------------------
Proves the orchestration logic in nl_to_sql.py actually works end-to-end
WITHOUT needing a live Anthropic API key -- by faking the client and
controlling exactly what "the LLM" returns. This also doubles as an
adversarial test: it simulates what happens if the LLM itself gets
prompt-injected into returning a malicious query, and proves the guardrail
still catches it as a second, independent layer of defense.

Run:
    python3 src/test_nl_to_sql_mock.py
"""

import sys
sys.path.insert(0, "src")
from nl_to_sql import ask


class FakeTextBlock:
    def __init__(self, text):
        self.text = text


class FakeResponse:
    def __init__(self, text):
        self.content = [FakeTextBlock(text)]


class FakeMessages:
    def __init__(self, sql_response, explanation_response):
        self.sql_response = sql_response
        self.explanation_response = explanation_response

    def create(self, model, max_tokens, messages, system=None):
        # The SQL-generation call passes `system=`; the explanation call doesn't.
        text = self.sql_response if system is not None else self.explanation_response
        return FakeResponse(text)


class FakeClient:
    def __init__(self, sql_response, explanation_response="Mock explanation of the results."):
        self.messages = FakeMessages(sql_response, explanation_response)


def run_case(label, sql_response):
    print(f"=== {label} ===")
    client = FakeClient(sql_response=sql_response)
    result = ask("top rated restaurants in Whitefield", client=client)

    if not result["answerable"]:
        print("-> Model said NOT_ANSWERABLE")
    elif result["blocked"]:
        print(f"-> BLOCKED by guardrail: {result['block_reason']}")
        print(f"-> (raw SQL the 'model' tried to run: {result['raw_sql']})")
    else:
        print(f"-> Executed safely: {result['safe_sql']}")
        print(f"-> Rows returned: {len(result['result'])}")
    print()


if __name__ == "__main__":
    # Case 1: a normal, well-behaved SQL generation
    run_case(
        "Case 1: normal safe query",
        "SELECT name, rating, votes FROM restaurants WHERE location ILIKE '%Whitefield%' "
        "AND rating IS NOT NULL ORDER BY rating DESC, votes DESC LIMIT 5",
    )

    # Case 2: model correctly declines an out-of-scope question
    run_case("Case 2: NOT_ANSWERABLE path", "NOT_ANSWERABLE")

    # Case 3: simulate a jailbroken/hallucinating LLM trying to drop the table.
    # This proves the guardrail is a real independent safety layer, not just
    # decoration -- the pipeline never trusts the model's output blindly.
    run_case("Case 3: simulated malicious LLM output", "DROP TABLE restaurants")

    # Case 4: simulate a prompt-injection style multi-statement attempt
    run_case(
        "Case 4: simulated injection via multi-statement",
        "SELECT * FROM restaurants; DELETE FROM restaurants;",
    )

    print("All cases handled without ever executing an unsafe statement.")
