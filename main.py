
import sqlite3
import json
import ast
import operator
import hashlib
import math
from pathlib import Path

MAX_ITERATIONS = 15
TOKEN_BUDGET = 2000
MAX_RETRIES = 2
MEMORY_WINDOW = 6

DB_FILE = "business.db"
SHORT_MEMORY_FILE = "short_term_memory.json"
LONG_MEMORY_FILE = "long_term_memory.json"
AUDIT_FILE = "audit_log.json"


def save_audit_log(state):
    path = Path(AUDIT_FILE)

    if path.exists():
        try:
            logs = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(logs, list):
                logs = []
        except (json.JSONDecodeError, OSError):
            logs = []
    else:
        logs = []

    logs.append({
        "goal": state["goal"],
        "steps": state["steps"],
        "tokens_used": state["tokens_used"],
        "status": state["status"]
    })

    path.write_text(
        json.dumps(logs, indent=4),
        encoding="utf-8"
    )


def setup_database():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sales (
                month TEXT PRIMARY KEY,
                total_sales REAL NOT NULL
            )
        """)

        sales_data = [
            ("January", 50000),
            ("February", 65000),
            ("March", 100000),
            ("April", 85000),
            ("May", 120000)
        ]

        conn.executemany(
            "INSERT OR IGNORE INTO sales VALUES (?, ?)",
            sales_data
        )


def query_sales(month):
    if not isinstance(month, str) or not month.strip():
        raise ValueError("Month must be a non-empty string")

    conn = sqlite3.connect(
        f"file:{DB_FILE}?mode=ro",
        uri=True
    )

    try:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT total_sales FROM sales WHERE month = ?",
            (month.strip().title(),)
        )

        result = cursor.fetchone()

        if result is None:
            raise ValueError(f"No sales data found for {month}")

        return {
            "month": month.strip().title(),
            "total_sales": result[0]
        }

    finally:
        conn.close()


def search_kb(query):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Invalid search query")

    knowledge_base = [
        "Employees receive 18 paid leave days per year.",
        "Employees receive 12 sick leave days per year.",
        "Planned leave must be requested 3 days in advance.",
        "Maximum 5 unused paid leave days can be carried forward.",
        "A medical certificate is required for sick leave exceeding 2 consecutive days."
    ]

    query_words = set(query.lower().split())
    results = []

    for document in knowledge_base:
        document_words = set(
            document.lower().replace(".", "").split()
        )

        score = len(query_words & document_words)

        if score > 0:
            results.append((score, document))

    results.sort(reverse=True)

    if not results:
        return ["No relevant knowledge found."]

    return [item[1] for item in results[:3]]


OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos
}


def safe_calculate_node(node):
    if isinstance(node, ast.Constant):
        if type(node.value) not in (int, float):
            raise ValueError("Only numbers are allowed")

        if not math.isfinite(node.value):
            raise ValueError("Invalid number")

        return node.value

    if isinstance(node, ast.BinOp):
        op_type = type(node.op)

        if op_type not in OPERATORS:
            raise ValueError("Operator not allowed")

        left = safe_calculate_node(node.left)
        right = safe_calculate_node(node.right)

        if isinstance(node.op, ast.Pow):
            if abs(right) > 10 or abs(left) > 1e10:
                raise ValueError("Power operation too large")

        if isinstance(node.op, ast.Div) and right == 0:
            raise ValueError("Division by zero")

        result = OPERATORS[op_type](left, right)

        if not isinstance(result, (int, float)):
            raise ValueError("Invalid calculation")

        if not math.isfinite(result) or abs(result) > 1e100:
            raise ValueError("Calculation result out of range")

        return result

    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)

        if op_type not in OPERATORS:
            raise ValueError("Unary operator not allowed")

        return OPERATORS[op_type](
            safe_calculate_node(node.operand)
        )

    raise ValueError("Unsafe expression")


def calculate(expression):
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("Expression must be a non-empty string")

    if len(expression) > 100:
        raise ValueError("Expression too long")

    tree = ast.parse(expression, mode="eval")

    return safe_calculate_node(tree.body)


def draft_email(to, subject, body):
    for value in (to, subject, body):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Email fields must be non-empty strings")

    if len(to) > 254 or len(subject) > 200 or len(body) > 5000:
        raise ValueError("Email content exceeds allowed limit")

    if "@" not in to or "." not in to.rsplit("@", 1)[-1]:
        raise ValueError("Invalid email address")

    print("\n========== EMAIL APPROVAL REQUIRED ==========")
    print("To:", to)
    print("Subject:", subject)
    print("Body:", body)

    approval = input(
        "Approve this email draft? (yes/no): "
    ).strip().lower()

    if approval != "yes":
        return {
            "status": "rejected",
            "to": to,
            "message": "Human approval denied. No email was sent."
        }

    return {
        "status": "approved",
        "to": to,
        "subject": subject,
        "body": body,
        "message": "Human approved the draft. Mock only - no email was sent."
    }


TOOL_REGISTRY = {
    "query_sales": {
        "function": query_sales,
        "schema": {
            "type": "object",
            "properties": {
                "month": {"type": "string"}
            },
            "required": ["month"],
            "additionalProperties": False
        }
    },

    "search_kb": {
        "function": search_kb,
        "schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"}
            },
            "required": ["query"],
            "additionalProperties": False
        }
    },

    "calculate": {
        "function": calculate,
        "schema": {
            "type": "object",
            "properties": {
                "expression": {"type": "string"}
            },
            "required": ["expression"],
            "additionalProperties": False
        }
    },

    "draft_email": {
        "function": draft_email,
        "schema": {
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"}
            },
            "required": ["to", "subject", "body"],
            "additionalProperties": False
        }
    }
}


def execute_tool(tool_name, raw_arguments):
    if tool_name not in TOOL_REGISTRY:
        return {"error": f"Unknown tool: {tool_name}"}

    try:
        if isinstance(raw_arguments, str):
            arguments = json.loads(raw_arguments)
        else:
            arguments = raw_arguments

        if not isinstance(arguments, dict):
            raise ValueError("Arguments must be a JSON object")

        schema = TOOL_REGISTRY[tool_name]["schema"]
        required = schema["required"]
        properties = schema["properties"]

        if set(arguments.keys()) != set(required):
            raise ValueError("Missing or unexpected arguments")

        for key, value in arguments.items():
            if key not in properties:
                raise ValueError(f"Unexpected argument: {key}")

            if properties[key]["type"] == "string":
                if not isinstance(value, str):
                    raise ValueError(f"{key} must be a string")

        result = TOOL_REGISTRY[tool_name]["function"](
            **arguments
        )

        return {"result": result}

    except (
        json.JSONDecodeError,
        TypeError,
        ValueError,
        SyntaxError,
        ZeroDivisionError,
        OverflowError
    ) as error:
        return {"error": str(error)}

    except Exception as error:
        return {"error": f"Tool execution failed: {error}"}


def load_short_memory():
    path = Path(SHORT_MEMORY_FILE)

    if not path.exists():
        return []

    try:
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        return data if isinstance(data, list) else []

    except (json.JSONDecodeError, OSError):
        return []


def save_short_memory(messages):
    Path(SHORT_MEMORY_FILE).write_text(
        json.dumps(messages[-MEMORY_WINDOW:], indent=4),
        encoding="utf-8"
    )


def create_embedding(text):
    vector = [0.0] * 64

    for word in text.lower().split():
        digest = hashlib.sha256(
            word.encode("utf-8")
        ).digest()

        index = int.from_bytes(
            digest[:4], "big"
        ) % 64

        vector[index] += 1.0

    magnitude = math.sqrt(
        sum(value * value for value in vector)
    )

    if magnitude:
        vector = [
            value / magnitude
            for value in vector
        ]

    return vector


def cosine_similarity(a, b):
    return sum(
        x * y for x, y in zip(a, b)
    )


def load_long_memory():
    path = Path(LONG_MEMORY_FILE)

    if not path.exists():
        return []

    try:
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        return data if isinstance(data, list) else []

    except (json.JSONDecodeError, OSError):
        return []


def save_long_memory(facts):
    memory = load_long_memory()

    for fact in facts[:3]:
        memory.append({
            "fact": fact,
            "embedding": create_embedding(fact)
        })

    Path(LONG_MEMORY_FILE).write_text(
        json.dumps(memory[-100:], indent=4),
        encoding="utf-8"
    )


def retrieve_long_memory(query, top_k=3):
    memories = load_long_memory()
    query_embedding = create_embedding(query)
    scored = []

    for item in memories:
        embedding = item.get("embedding", [])
        fact = item.get("fact", "")

        if len(embedding) == len(query_embedding):
            score = cosine_similarity(
                query_embedding,
                embedding
            )

            scored.append((score, fact))

    scored.sort(reverse=True)

    return [
        fact for score, fact in scored[:top_k]
        if score > 0
    ]


def create_state(goal):
    return {
        "goal": goal,
        "messages": [],
        "steps": [],
        "tokens_used": 0,
        "status": "running"
    }


def estimate_tokens(value):
    return max(1, len(str(value)) // 4)


def run_agent(goal):
    state = create_state(goal)

    print("\n" + "=" * 55)
    print("NEW AGENT RUN")
    print("=" * 55)
    print("Goal:", goal)

    previous_facts = retrieve_long_memory(goal)

    print("\nLong-Term Memory Retrieved:")

    if previous_facts:
        for fact in previous_facts:
            print("-", fact)
    else:
        print("No previous memories found.")

    recent_messages = load_short_memory()

    if recent_messages:
        print("\nRecent Short-Term Memory:")

        for message in recent_messages:
            print("-", message)

    context = {}
    iteration = 0

    def run_step(thought, tool_name, arguments):
        nonlocal iteration

        if iteration >= MAX_ITERATIONS:
            state["status"] = "max_iterations_reached"
            return False

        if state["tokens_used"] >= TOKEN_BUDGET:
            state["status"] = "token_budget_exceeded"
            return False

        iteration += 1

        state["tokens_used"] += estimate_tokens(
            thought + str(arguments)
        )

        print(f"\n--- STEP {iteration} ---")
        print("Thought:", thought)
        print("Action:", tool_name)
        print("Arguments:", arguments)

        if tool_name == "Final Answer":
            return False

        raw_arguments = (
            arguments if isinstance(arguments, str)
            else json.dumps(arguments)
        )

        observation = None

        for attempt in range(MAX_RETRIES + 1):
            observation = execute_tool(
                tool_name,
                raw_arguments
            )

            if "error" not in observation:
                break

            print(
                f"Tool error (attempt {attempt + 1}):",
                observation["error"]
            )

            if attempt < MAX_RETRIES:
                print("Retrying tool...")

        print("Observation:", observation)

        state["tokens_used"] += estimate_tokens(
            observation
        )

        state["steps"].append({
            "thought": thought,
            "action": tool_name,
            "arguments": arguments,
            "observation": observation
        })

        state["messages"].append(
            f"{tool_name}: {observation}"
        )

        if "error" in observation:
            state["status"] = "failed"
            return False

        result = observation["result"]
        context[tool_name] = result

        if (
            tool_name == "draft_email"
            and result.get("status") == "rejected"
        ):
            state["status"] = "rejected"
            return False

        return True

    goal_lower = goal.lower()
    final_answer = ""

    if "previous" in goal_lower or "remember" in goal_lower:
        if previous_facts:
            final_answer = (
                "Retrieved from long-term memory: "
                + " | ".join(previous_facts)
            )
        else:
            final_answer = (
                "No relevant previous result was found "
                "in long-term memory."
            )

    elif "sales" in goal_lower:
        month = "March"

        for candidate in (
            "January",
            "February",
            "March",
            "April",
            "May"
        ):
            if candidate.lower() in goal_lower:
                month = candidate
                break

        proceed = run_step(
            "I need to retrieve the requested month's sales.",
            "query_sales",
            {"month": month}
        )

        if proceed and "query_sales" in context:
            sales = context["query_sales"]["total_sales"]

            if "12%" in goal_lower or "12 percent" in goal_lower:
                proceed = run_step(
                    "I need to calculate 12 percent of the sales.",
                    "calculate",
                    {
                        "expression": f"{sales} * 12 / 100"
                    }
                )

                if proceed and "calculate" in context:
                    final_answer = (
                        f"{month} sales: {sales}. "
                        f"12% of sales: {context['calculate']}."
                    )
                else:
                    final_answer = "Calculation could not be completed."
            else:
                final_answer = f"{month} sales: {sales}."
        else:
            final_answer = "Sales query could not be completed."

    elif "leave" in goal_lower or "sick" in goal_lower:
        proceed = run_step(
            "I need to search the company knowledge base.",
            "search_kb",
            {"query": goal}
        )

        if proceed and "search_kb" in context:
            final_answer = str(context["search_kb"])
        else:
            final_answer = "Knowledge search failed."

    elif "email" in goal_lower or "draft" in goal_lower:
        proceed = run_step(
            "I need to prepare an email draft and request human approval.",
            "draft_email",
            {
                "to": "manager@company.com",
                "subject": "Business Operations Update",
                "body": "Hello Manager, the business operations report is ready."
            }
        )

        if state["status"] == "rejected":
            final_answer = (
                "Email draft rejected by human approval. "
                "No email was sent."
            )
        elif proceed and "draft_email" in context:
            final_answer = str(context["draft_email"])
        else:
            final_answer = "Email draft failed."

    else:
        final_answer = "Goal not supported by this demo planner."

    if state["status"] == "running":
        state["tokens_used"] += estimate_tokens(final_answer)

        if state["tokens_used"] <= TOKEN_BUDGET:
            print("\nAction: Final Answer")
            print("Observation:", final_answer)
            state["status"] = "completed"
        else:
            state["status"] = "token_budget_exceeded"
            final_answer = "Token budget exceeded."

    recent_messages.extend(state["messages"])
    save_short_memory(recent_messages)

    if state["status"] in ("completed", "rejected"):
        facts = [
            f"Previous goal: {goal}",
            f"Previous result: {final_answer}"
        ]

        save_long_memory(facts)

    save_audit_log(state)

    print("\nFINAL STATE")
    print(json.dumps(state, indent=4))

    print("\nFinal Answer:", final_answer)
    print("Tokens Used:", state["tokens_used"])
    print("Status:", state["status"])

    return state


if __name__ == "__main__":
    setup_database()

    goals = [
        "What were March sales and what is 12% of that?",
        "How many paid leave days do employees get?",
        "Draft an email to my manager about the business operations report."
    ]

    for goal in goals:
        run_agent(goal)

    print("\n\n" + "#" * 55)
    print("SECOND RUN - MEMORY TEST")
    print("#" * 55)

    run_agent("What were the previous sales results?")
