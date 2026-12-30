"""Week 2 Monday: connect to the Salesforce dev org and run one SOQL query."""
import os
import sys

from dotenv import load_dotenv
from simple_salesforce import Salesforce
from simple_salesforce.exceptions import SalesforceAuthenticationFailed

# 1. Load settings from .env and stop early if any are missing
load_dotenv()

REQUIRED = ["SF_DOMAIN", "SF_CONSUMER_KEY", "SF_CONSUMER_SECRET"]
missing = [name for name in REQUIRED if not os.getenv(name)]
if missing:
    sys.exit(f"Missing from .env: {', '.join(missing)}")

# 2. Log in with the client credentials flow
try:
    sf = Salesforce(
        domain=os.getenv("SF_DOMAIN"),
        consumer_key=os.getenv("SF_CONSUMER_KEY"),
        consumer_secret=os.getenv("SF_CONSUMER_SECRET"),
    )
except SalesforceAuthenticationFailed as err:
    sys.exit(f"Login failed: {err}")

print(f"Connected to {sf.sf_instance} (API v{sf.sf_version})\n")

# 3. Run one SOQL query
query = """
    SELECT Name, Amount, StageName, CloseDate
    FROM Opportunity
    WHERE IsWon = true
    ORDER BY CloseDate DESC
    LIMIT 5
"""
result = sf.query(query)

# 4. Print what came back
print(f"Rows found: {result['totalSize']}\n")
for row in result["records"]:
    amount = row["Amount"] or 0
    print(f"{row['CloseDate']}  ${amount:>10,.2f}  {row['Name']}")