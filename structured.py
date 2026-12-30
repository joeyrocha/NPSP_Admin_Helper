import json
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()
MODEL = os.getenv("OPENAI_MODEL")

SYSTEM_PROMPT = """You turn a Salesforce NPSP admin's plain-English question into the parts of one SOQL query.
- object: the API name of the single object to query (for example Opportunity, Contact, Account).
- fields: the API names of the fields to return. Always include Id.
- filter: the WHERE clause without the word WHERE, or null if no filter is needed.
- Use SOQL date literals like LAST_MONTH or THIS_YEAR where they fit.
- Only use fields you are confident exist in NPSP. If you are unsure, say so in notes.
- notes: one sentence on any assumption you made, or null.
- limit: how many rows to return. Use the number the user asks for, or 10 if they don't say.
"""

QUERY_SCHEMA = {
    "type": "object",
    "properties": {
        "object": {"type": "string"},
        "fields": {"type": "array", "items": {"type": "string"}},
        "filter": {"type": ["string", "null"]},
        "notes": {"type": ["string", "null"]},
        "limit": {"type": "integer"},
    },
    "required": ["object", "fields", "filter", "notes", "limit"],
    "additionalProperties": False,
}


def plan_query(question):
    """Ask the model to turn a question into a query plan (a Python dictionary)."""
    response = client.responses.create(
        model=MODEL,
        instructions=SYSTEM_PROMPT,
        input=question,
        max_output_tokens=1000,
        text={
            "format": {
                "type": "json_schema",
                "name": "soql_query_plan",
                "schema": QUERY_SCHEMA,
                "strict": True,
            }
        },
    )
    raw = response.output_text
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        print(f"\n(Could not parse the model's reply. Raw text was:)\n{raw}\n")
        return None


def build_soql(plan):
    """Turn the plan into a SOQL string. We print it but do not run it yet."""
    soql = f"SELECT {', '.join(plan['fields'])} FROM {plan['object']}"
    if plan["filter"]:
        soql += f" WHERE {plan['filter']}"
        soql += f" LIMIT {plan['limit']}"
    return soql


print("Query planner. Ask a question about your NPSP data. Type 'quit' to exit.\n")

while True:
    question = input("You: ").strip()
    if not question:
        continue
    if question.lower() in ("quit", "exit"):
        break

    plan = plan_query(question)
    if plan is None:
        continue

    print("\nParsed plan:")
    print(json.dumps(plan, indent=2))
    print(f"\nObject: {plan['object']}  |  Field count: {len(plan['fields'])}")
    print(f"\nSOQL:\n{build_soql(plan)}\n")