"""Week 3 Wednesday: the agent sets row limits and logs every tool call."""
import json
import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

from describe_tool import describe_object
from soql_tool import MAX_ROWS, connect, run_soql
from tool_log import log_tool_call

# The most tool calls for one question: lookups, queries and retries all count
MAX_TOOL_CALLS = 6

INSTRUCTIONS = f"""You help Salesforce admins at small nonprofits that use NPSP.
When a question needs data from the org, use the tools to get it.
When it does not need org data, answer in plain language without calling a tool.

Looking up fields:
- Before your first query on an object, call describe_object to get its real field names.
- Use only field names, relationship names and picklist values that describe_object returned. Never guess them.
- Describe each object only once per question.
- If no field fits what the user asked for, say so instead of using a different one silently.

Writing queries:
- Donations are Opportunity records. Received donations have IsWon = true.
- Recurring donations are npe03__Recurring_Donation__c records, not Opportunity.
- Use SOQL date literals such as LAST_MONTH or THIS_YEAR where they fit.
- Select only the fields you need to answer the question.
- When you list records, set LIMIT to the number the user asked for. The most you can get is {MAX_ROWS}.
- For counts and totals, use COUNT(Id) or SUM() in the query instead of adding up rows. Do not use COUNT(), and do not add LIMIT to a total.
- Do not put a subquery in the SELECT list. Query the child object and use parent fields, such as Account.Name on Contact.

Using results:
- If ok is false, read the error, fix the problem, and try again. Do not repeat the same call.
- If ok is true with no rows, say that nothing matched. That is an answer, not an error.
- If hit_limit is true, the list stopped at the limit and there may be more records. Never report the number of rows as the total.
- If hit_limit is true and the user did not ask for a set number of records, tell them the list may be incomplete.
- Answer in plain English using only what the tools returned. Never make up names or numbers.
- If you could not get the data, say so and say what went wrong."""


# 1. Describe a tool to the model. Both of our tools take one piece of text.
def make_tool(name, description, input_name, input_description):
    return {
        "type": "function",
        "name": name,
        "description": description,
        "parameters": {
            "type": "object",
            "properties": {
                input_name: {"type": "string", "description": input_description}
            },
            "required": [input_name],
            "additionalProperties": False,
        },
        "strict": True,
    }


TOOLS = [
    make_tool(
        "describe_object",
        "List the real fields on one Salesforce object: API name, label, type, "
        "lookup relationships and picklist values. Use it before querying the object.",
        "object_name",
        "The object's API name, such as Contact or npe03__Recurring_Donation__c.",
    ),
    make_tool(
        "run_soql",
        "Run one read-only SOQL SELECT query against the Salesforce NPSP org.",
        "query",
        "A complete SOQL query that starts with SELECT.",
    ),
]


# 2. Run whichever tool the model asked for
def run_tool(sf, name, arguments):
    if name == "describe_object":
        return describe_object(sf, arguments["object_name"])
    if name == "run_soql":
        return run_soql(sf, arguments["query"])
    return {"ok": False, "error": f"There is no tool called {name}."}


# 3. Print a short summary so you can follow along
def print_result(result):
    if result.get("query_sent"):
        print(f"  Sent: {result['query_sent']}")
    if not result["ok"]:
        print(f"  Failed: {result['error']}")
    elif "fields" in result:
        size = len(json.dumps(result))
        print(f"  OK: {result['field_count']} fields ({size:,} characters sent to the model)")
    else:
        note = " (hit the limit, there may be more)" if result["hit_limit"] else ""
        print(f"  OK: {result['returned']} rows{note}")


# 4. Send the whole conversation so far to the model
def ask_model(client, model, history, allow_tools):
    return client.responses.create(
        model=model,
        instructions=INSTRUCTIONS,
        input=history,
        tools=TOOLS,
        tool_choice="auto" if allow_tools else "none",
        parallel_tool_calls=False,
    )


# 5. The loop: ask, run the tool, log it, send back the result, repeat
def run_agent(client, model, sf, question):
    history = [{"role": "user", "content": question}]
    calls_made = 0

    while True:
        # Once the limit is reached, the model can only answer in words
        allow_tools = calls_made < MAX_TOOL_CALLS
        response = ask_model(client, model, history, allow_tools)
        history += response.output

        calls = [item for item in response.output if item.type == "function_call"]
        if not calls or not allow_tools:
            return response.output_text or "The model did not return an answer."

        for call in calls:
            calls_made += 1
            arguments = json.loads(call.arguments)
            tool_input = ", ".join(arguments.values())
            print(f"\n[Step {calls_made} of {MAX_TOOL_CALLS}] {call.name}: {tool_input}")

            result = run_tool(sf, call.name, arguments)
            print_result(result)
            log_tool_call(question, calls_made, call.name, tool_input, result)

            # call_id tells the model which request this result belongs to
            history.append(
                {
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": json.dumps(result),
                }
            )


# 6. Ask one question
if __name__ == "__main__":
    load_dotenv()
    model = os.getenv("OPENAI_MODEL")
    if not os.getenv("OPENAI_API_KEY") or not model:
        sys.exit("Check .env: OPENAI_API_KEY and OPENAI_MODEL are both required.")

    question = input("Ask about your org: ").strip()
    if not question:
        sys.exit("No question entered.")

    answer = run_agent(OpenAI(), model, connect(), question)
    print(f"\nAnswer:\n{answer}")
