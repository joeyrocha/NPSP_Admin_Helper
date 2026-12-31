"""Week 3 Wednesday: run_soql() is SELECT-only, and now sets a row limit before the query runs."""
import os
import re
import sys

from dotenv import load_dotenv
from simple_salesforce import Salesforce
from simple_salesforce.exceptions import SalesforceError

# The most rows any query can ask Salesforce for
MAX_ROWS = 50

# SELECT queries can still end in clauses that touch the org, so block those too
BLOCKED_CLAUSES = re.compile(
    r"\b(FOR\s+(VIEW|REFERENCE|UPDATE)|UPDATE\s+(TRACKING|VIEWSTAT))\b",
    re.IGNORECASE,
)
QUOTED_TEXT = re.compile(r"'(?:\\.|[^'\\])*'")

# Patterns that help us set the row limit
CHILD_SUBQUERY = re.compile(r"(,|\bSELECT)\s*\(\s*SELECT\b", re.IGNORECASE)
EMPTY_COUNT = re.compile(r"\bCOUNT\s*\(\s*\)", re.IGNORECASE)
AGGREGATE = re.compile(r"\b(COUNT|COUNT_DISTINCT|SUM|AVG|MIN|MAX)\s*\(", re.IGNORECASE)
GROUP_BY = re.compile(r"\bGROUP\s+BY\b", re.IGNORECASE)
LIMIT = re.compile(r"\bLIMIT\s+(\d+)", re.IGNORECASE)
OFFSET = re.compile(r"\bOFFSET\s+\d+", re.IGNORECASE)


# 1. Log in to the dev org
def connect():
    load_dotenv()
    required = ["SF_DOMAIN", "SF_CONSUMER_KEY", "SF_CONSUMER_SECRET"]
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        sys.exit(f"Missing from .env: {', '.join(missing)}")
    return Salesforce(
        domain=os.getenv("SF_DOMAIN"),
        consumer_key=os.getenv("SF_CONSUMER_KEY"),
        consumer_secret=os.getenv("SF_CONSUMER_SECRET"),
    )


# 2. Cover quoted text with x's of the same length, so a donor name can't look like a clause
def hide_quotes(query):
    return QUOTED_TEXT.sub(lambda match: "'" + "x" * (len(match.group()) - 2) + "'", query)


# 3. The guardrail: return a reason to refuse, or None if the query is fine
def check_query(query):
    words = query.split()
    if not words or words[0].upper() != "SELECT":
        return "Only SELECT queries are allowed."
    hidden = hide_quotes(query)
    if BLOCKED_CLAUSES.search(hidden):
        return "FOR VIEW, FOR REFERENCE, FOR UPDATE and UPDATE clauses are not allowed."
    if CHILD_SUBQUERY.search(hidden):
        return (
            "Subqueries in the SELECT list are not allowed. Query the child object "
            "instead and use parent fields, such as SELECT Name, Account.Name FROM Contact."
        )
    if EMPTY_COUNT.search(hidden):
        return "Use COUNT(Id) instead of COUNT()."
    return None


# 4. The row limit: return the query to run, and its limit (None if it has no limit)
def limit_rows(query):
    hidden = hide_quotes(query)

    # A total without GROUP BY is always one row, and Salesforce rejects LIMIT on it
    if AGGREGATE.search(hidden) and not GROUP_BY.search(hidden):
        return query, None

    # The query already has a LIMIT: keep it, unless it is too high
    found = LIMIT.search(hidden)
    if found:
        limit = min(int(found.group(1)), MAX_ROWS)
        return f"{query[:found.start()]}LIMIT {limit}{query[found.end():]}", limit

    # No LIMIT: add one. SOQL wants it before OFFSET.
    offset = OFFSET.search(hidden)
    if offset:
        return f"{query[:offset.start()]}LIMIT {MAX_ROWS} {query[offset.start():]}", MAX_ROWS
    return f"{query} LIMIT {MAX_ROWS}", MAX_ROWS


# 5. The tool: check, limit, query, and always return a dictionary
def run_soql(sf, query):
    query = query.strip().rstrip(";").rstrip()
    problem = check_query(query)
    if problem:
        return {"ok": False, "query_sent": None, "error": problem}

    query, limit = limit_rows(query)
    try:
        result = sf.query(query)
    except SalesforceError as err:
        return {
            "ok": False,
            "query_sent": query,
            "error": f"Salesforce rejected the query: {err.content}",
        }

    rows = []
    for record in result["records"]:
        rows.append({k: v for k, v in record.items() if k != "attributes"})
    return {
        "ok": True,
        "query_sent": query,
        "returned": len(rows),
        "hit_limit": limit is not None and len(rows) == limit,
        "rows": rows,
    }


# 6. Try it: this part only runs when you run this file directly
if __name__ == "__main__":
    sf = connect()
    tests = [
        "SELECT Id FROM Contact",
        "SELECT Id FROM Contact LIMIT 500",
        "select Id from Contact limit 3",
        "SELECT COUNT(Id) FROM Contact",
        "SELECT COUNT() FROM Contact",
        "SELECT Name, (SELECT Name FROM Contacts) FROM Account",
        "SELECT Id FROM Contact WHERE LastName = 'No LIMIT 5'",
        "DELETE FROM Contact",
        "SELECT Id FROM Contact LIMIT 1 FOR VIEW",
        "SELECT Fake_Field__c FROM Contact",
    ]
    for query in tests:
        result = run_soql(sf, query)
        print(f"\nAsked: {query}")
        print(f"Sent:  {result['query_sent']}")
        if result["ok"]:
            print(f"OK: {result['returned']} rows, hit_limit: {result['hit_limit']}")
        else:
            print(f"Refused or failed: {result['error']}")