"""
sql_prompt.py
--------------
Phase 2. Builds the prompt sent to the LLM to translate a natural-language
question into DuckDB SQL. Schema and few-shot examples are grounded in the
ACTUAL cleaned data (checked via real queries), not guessed column/location
names -- an LLM prompted with a wrong schema will confidently generate SQL
that references columns/values that don't exist.
"""

SCHEMA_CONTEXT = """
Table: restaurants
  restaurant_id   INTEGER  primary key
  name            TEXT
  location        TEXT     -- Bengaluru neighborhood, e.g. 'Whitefield', 'HSR', 'Indiranagar'
  rest_type       TEXT     -- e.g. 'Casual Dining', 'Quick Bites'
  listed_in_type  TEXT     -- comma-joined Zomato categories, e.g. 'Buffet, Delivery'
  rating          FLOAT    -- 0-5, NULL if unrated
  votes           INTEGER
  cost_for_two    FLOAT    -- approx cost for two people, INR
  online_order    BOOLEAN
  book_table      BOOLEAN

Table: restaurant_cuisines
  restaurant_id   INTEGER  -- foreign key -> restaurants.restaurant_id
  cuisine         TEXT     -- e.g. 'North Indian', 'Chinese', 'South Indian'
""".strip()

FEW_SHOT_EXAMPLES = [
    {
        "question": "top 5 rated restaurants in Indiranagar",
        "sql": "SELECT name, rating, votes FROM restaurants "
               "WHERE location ILIKE '%Indiranagar%' AND rating IS NOT NULL "
               "ORDER BY rating DESC, votes DESC LIMIT 5",
    },
    {
        "question": "average cost for two in HSR",
        "sql": "SELECT ROUND(AVG(cost_for_two), 0) AS avg_cost FROM restaurants "
               "WHERE location ILIKE '%HSR%' AND cost_for_two IS NOT NULL",
    },
    {
        "question": "restaurants in Koramangala that serve both Chinese and North Indian food",
        "sql": "SELECT r.name, r.rating FROM restaurants r "
               "WHERE r.location ILIKE '%Koramangala%' "
               "AND EXISTS (SELECT 1 FROM restaurant_cuisines c WHERE c.restaurant_id = r.restaurant_id AND c.cuisine = 'Chinese') "
               "AND EXISTS (SELECT 1 FROM restaurant_cuisines c WHERE c.restaurant_id = r.restaurant_id AND c.cuisine = 'North Indian') "
               "ORDER BY r.rating DESC LIMIT 20",
    },
    {
        "question": "which locations have the most restaurants",
        "sql": "SELECT location, COUNT(*) AS n FROM restaurants GROUP BY location ORDER BY n DESC LIMIT 10",
    },
]

SYSTEM_PROMPT = f"""You translate a user's natural-language question about Bengaluru \
restaurants into a single DuckDB SQL query.

SCHEMA:
{SCHEMA_CONTEXT}

RULES:
- Output ONLY the SQL query. No explanation, no markdown code fences, no commentary.
- Only ever write a SELECT statement.
- Use ILIKE with wildcards for location/name matching (data has inconsistent casing/spacing).
- If the question cannot be answered from this schema (e.g. asks for something not \
in these tables, or asks to predict the future), output exactly: NOT_ANSWERABLE
- Always include a LIMIT unless the user asks for an aggregate with no grouping.
"""


def build_messages(question: str) -> list[dict]:
    """Returns the `messages` list ready to pass to client.messages.create()."""
    few_shot_text = "\n\n".join(
        f"Q: {ex['question']}\nSQL: {ex['sql']}" for ex in FEW_SHOT_EXAMPLES
    )
    user_content = f"{few_shot_text}\n\nQ: {question}\nSQL:"
    return [{"role": "user", "content": user_content}]


if __name__ == "__main__":
    msgs = build_messages("cheapest highly rated cafes in Jayanagar")
    print("--- SYSTEM PROMPT ---")
    print(SYSTEM_PROMPT)
    print("\n--- USER MESSAGE (few-shot + question) ---")
    print(msgs[0]["content"])
