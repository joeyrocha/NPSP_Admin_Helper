"""Week 3 Wednesday: write one line to a log file for every tool call. No record values."""
import json
from datetime import datetime
from pathlib import Path

from soql_tool import QUOTED_TEXT

LOG_FILE = Path(__file__).parent / "logs" / "tool_calls.jsonl"


# 1. Quoted text in a query can be a donor's name, so replace it with '***'
def mask_query(query):
    return QUOTED_TEXT.sub("'***'", query)


# 2. Salesforce errors repeat part of the query, so clean those too
def mask_error(error, query):
    marker = "ERROR at Row"
    if marker in error:
        error = marker + error.split(marker, 1)[1]
    for quoted in QUOTED_TEXT.findall(query):
        value = quoted[1:-1]
        for version in (value, value.replace("\\", "")):
            if version:
                error = error.replace(version, "***")
    return error.replace("\\n", " ")


# 3. Add one line to the log. It never touches result["rows"].
def log_tool_call(question, step, tool, tool_input, result):
    query = result.get("query_sent") or tool_input
    error = result.get("error")
    entry = {
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "question": question,
        "step": step,
        "tool": tool,
        "query": mask_query(query),
        "ok": result["ok"],
        "error": mask_error(error, query) if error else None,
        "row_count": result.get("returned"),
        "hit_limit": result.get("hit_limit"),
    }
    LOG_FILE.parent.mkdir(exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry) + "\n")


# 4. Run this file directly to read the last 10 entries
if __name__ == "__main__":
    if not LOG_FILE.exists():
        print("No log yet. Ask the agent a question first.")
    else:
        for line in LOG_FILE.read_text(encoding="utf-8").splitlines()[-10:]:
            print(json.dumps(json.loads(line), indent=2))
