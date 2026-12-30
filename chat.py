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

history = []

print("NPSP helper. Type 'quit' to exit, 'reset' to clear the conversation.\n")

while True:
    question = input("You: ").strip()

    if not question:
        continue
    if question.lower() in ("quit", "exit"):
        break
    if question.lower() == "reset":
        history = []
        print("(Conversation cleared.)\n")
        continue

    history.append({"role": "user", "content": question})

    response = client.responses.create(
        model=MODEL,
        instructions=SYSTEM_PROMPT,
        input=history[-6:],
        max_output_tokens=1000,
    )
    answer = response.output_text

    history.append({"role": "assistant", "content": answer})

    print(f"\nAssistant: {answer}\n")
    print(f"(Messages in history: {len(history)} | Input tokens this call: {response.usage.input_tokens})\n")