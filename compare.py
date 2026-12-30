import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()
MODEL = os.getenv("OPENAI_MODEL")

SYSTEM_PROMPT = """You are an assistant for Salesforce admins at small nonprofits that use the Nonprofit Success Pack (NPSP).
- Assume the user knows Salesforce admin basics but may be new to some NPSP features.
- Use NPSP terminology and name the specific NPSP Settings, objects, or fields involved.
- Prefer configuration, validation rules, Flow or any other declaritive approach over Apex code unless strictly specified with Admin.
- If you are not sure a feature or setting exists, say so instead of guessing.
- Recommend testing any change in a sandbox before production.
- Start with a direct one or two sentence answer, then give steps only if needed."""

QUESTION = "How do I give credit to a board member who solicited a donation from someone else?"


def ask(question, system_prompt=None):
    params = {
        "model": MODEL,
        "input": question,
        "max_output_tokens": 800,
    }
    if system_prompt:
        params["instructions"] = system_prompt
    response = client.responses.create(**params)
    return response.output_text


print("=" * 60)
print("WITHOUT system prompt")
print("=" * 60)
print(ask(QUESTION))

print()
print("=" * 60)
print("WITH system prompt")
print("=" * 60)
print(ask(QUESTION, SYSTEM_PROMPT))