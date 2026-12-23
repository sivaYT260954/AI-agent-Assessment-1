
# Business Operations Agent – Task 1

## 1. Project Overview

Built a Business Operations Agent using Python. The agent can query sales data, search a knowledge base, perform calculations and draft emails.

## 2. Technologies Used

- Python 3.12
- SQLite Database
- JSON
- Python AST Module
- Hash-based Embeddings
- Python Standard Library

## 3. Tools Implemented

Four tools are registered in the agent:

1. **query_sales(month)** – Retrieves monthly sales data from SQLite using parameterized SQL queries.
2. **search_kb(query)** – Searches the company knowledge base.
3. **calculate(expression)** – Performs safe mathematical calculations without using eval().
4. **draft_email(to, subject, body)** – Creates a mock email draft without sending an actual email.

Each tool includes a JSON schema.

## 4. Agent Core

- Maximum iterations: 15
- Token budget: 2000
- Tool retry limit: 2
- State dictionary includes goal, messages, steps, tokens_used and status.
- Displays Thought, Action and Observation.
- Handles invalid JSON arguments and tool errors.
- Uses a Final Answer marker.

## 5. Memory Implementation

**Short-Term Memory:**
- Stores recent messages in JSON.
- Uses a sliding window of 6 messages.

**Long-Term Memory:**
- Stores facts with 64-dimensional feature-hashing embeddings.
- Uses cosine similarity to retrieve previous facts.
- Stores up to 3 facts per successful run.

## 6. Test Results

| Test | Expected Result | Status |
|---|---|---|
| March Sales | 100000 | PASS |
| 12% Calculation | 12000 | PASS |
| Knowledge Base Search | 18 paid leave days | PASS |
| Email Draft | Mock draft created | PASS |
| Short-Term Memory | Previous messages retrieved | PASS |
| Long-Term Memory | Previous facts retrieved | PASS |

## 7. Project Files

- main.py – Main agent implementation.
- business.db – SQLite sales database (auto-created).
- short_term_memory.json – Short-term memory (auto-created).
- long_term_memory.json – Long-term embedding memory (auto-created).

## 8. Safety Features

- Read-only SQLite sales queries.
- Parameterized SQL statements.
- Safe calculator without eval().
- JSON argument validation.
- Mock email drafting; no actual email is sent.
- Token budget and iteration limits.

## 9. How to Run

```bash
py main.py
```

## 10. Conclusion

Successfully implemented and tested the core Business Operations Agent with four registered tools, SQLite sales queries, knowledge base search, safe calculations, mock email drafting and persistent memory.

**Note:** The current implementation uses a rule-based demo planner and feature-hashing embeddings. Human approval, automatic tool retries and a separate persistent audit log are planned improvements.