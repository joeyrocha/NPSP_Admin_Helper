"""Week 2 Wednesday: the model writes the SOQL, and run_soql() decides whether to run it."""
import json
import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

from soql_tool import connect, run_soql
# Temporary: hard-coded field names. Replace with a describe_object() tool later.
INSTRUCTIONS = """You help Salesforce admins at small nonprofits that use NPSP.
When a question needs data from the org, call run_soql with one SOQL query.
When it does not need org data, answer in plain language without calling the tool.
- Donations are Opportunity records. Received donations have IsWon = true.
- Recurring donations are npe03__Recurring_Donation__c records, not Opportunity.
- Use SOQL date literals such as LAST_MONTH or THIS_YEAR where they fit.
- Add LIMIT 50 or less when you list records.
- On npe03__Recurring_Donation__c, use only these fields: Id, Name, npe03__Amount__c, npe03__Installment_Period__c, npe03__Next_Payment_Date__c, npsp__Status__c.
- If a question needs a field that is not listed, say so instead of guessing.
"""

# 1. The tool description: this is all the model knows about run_soql()
TOOLS = [
    {
        "type": "function",
        "name": "run_soql",
        "description": "Run one read-only SOQL SELECT query against the Salesforce NPSP org.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "A complete SOQL query that starts with SELECT.",
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "strict": True,
    }
]


# 2. Send the question and the tool description to the model
def ask_model(client, model, question):
    return client.responses.create(
        model=model,
        instructions=INSTRUCTIONS,
        input=question,
        tools=TOOLS,
        parallel_tool_calls=False,
    )


# 3. If the model asked for the tool, our code runs it
def handle_response(sf, response):
    for item in response.output:
        if item.type == "function_call" and item.name == "run_soql":
            query = json.loads(item.arguments)["query"]
            print(f"\nModel wrote:\n  {query}")
            result = run_soql(sf, query)
            print("\nrun_soql() returned:")
            print(json.dumps(result, indent=2))
            return
    print(f"\nNo query needed. Model said:\n  {response.output_text}")


# 4. Ask one question
if __name__ == "__main__":
    load_dotenv()
    model = os.getenv("OPENAI_MODEL")
    if not os.getenv("OPENAI_API_KEY") or not model:
        sys.exit("Check .env: OPENAI_API_KEY and OPENAI_MODEL are both required.")

    question = input("Ask about your org: ").strip()
    if not question:
        sys.exit("No question entered.")

    response = ask_model(OpenAI(), model, question)
    handle_response(connect(), response)