import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()

response = client.responses.create(
    model=os.getenv("OPENAI_MODEL"),
    input="What is a Household Account in Salesforce NPSP?",
    max_output_tokens=500,
)
print(response.output_text)