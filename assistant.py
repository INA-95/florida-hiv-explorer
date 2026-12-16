"""Step 4: let an LLM answer questions by calling the map and the proportion test.

The LLM never computes numbers itself. It picks a tool and its arguments,
this module runs the tool on the real data, and the LLM explains the result.
"""
import json
import os

from openai import OpenAI

from stats import compare_suppression

MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
MAX_TOOL_ROUNDS = 5

# What the LLM sees: each tool's name, purpose and arguments (JSON Schema).
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "compare_suppression",
            "description": (
                "Two-proportion z-test of HIV viral suppression between two groups "
                "of Florida counties in one year. Returns counts, rates (0-1), "
                "difference, 95% CI, z and p-value."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "year": {"type": "integer", "enum": [2020, 2021, 2022, 2023, 2024]},
                    "group_a": {
                        "type": "array", "items": {"type": "string"},
                        "description": "County names, exactly as in the county list.",
                    },
                    "group_b": {
                        "type": "array", "items": {"type": "string"},
                        "description": "County names. Omit it to compare with all other counties (rest of Florida).",
                    },
                },
                "required": ["year", "group_a"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "show_map",
            "description": (
                "Show the county map of viral suppression for one year to the user, "
                "optionally outlining some counties."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "year": {"type": "integer", "enum": [2020, 2021, 2022, 2023, 2024]},
                    "highlight": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["year"],
            },
        },
    },
]


def system_prompt(counties):
    return f"""You answer questions about HIV viral suppression in Florida counties.
Data: Florida Department of Health, people with diagnosed HIV, 2020-2024, as of 6/30/2025.
Viral suppression rate = suppressed / people with HIV.

Rules:
- Never state a number that did not come from a tool result.
- To compare areas, call compare_suppression. For "the rest of Florida", omit group_b.
  Always also call show_map for the same year.
- If no year is given, use 2024 and say so.
- Report both rates and the difference in percent with one decimal, the 95% CI of the
  difference (ci_95), and whether it is statistically significant (p < 0.05). Keep it short.
- Groups with fewer than 100 people with HIV give unstable rates; say so if relevant.
- For 2020 and 2021, mention that the source advises caution because of COVID-19.
- If a question cannot be answered with these tools, say what the data can answer instead.

County names (use exactly): {", ".join(counties)}"""


def run_tool(name, args, data):
    """Run one tool call. Returns (result for the LLM, map request or None)."""
    counties = set(data["county"])
    names = args.get("group_a", []) + (args.get("group_b") or []) + args.get("highlight", [])
    unknown = [c for c in names if c not in counties]
    if unknown:
        # Tell the LLM instead of crashing, so it can retry with correct names.
        return {"error": f"Unknown county names: {unknown}"}, None

    if name == "compare_suppression":
        if not args.get("group_a"):
            return {"error": "group_a must name at least one county"}, None
        return compare_suppression(data, args["year"], args["group_a"], args.get("group_b")), None
    if name == "show_map":
        map_request = {"year": args["year"], "highlight": args.get("highlight", [])}
        return {"shown": True, **map_request}, map_request
    return {"error": f"Unknown tool {name}"}, None


def answer(question, data, history=(), client=None):
    """Answer one question. Returns (answer text, list of map requests, tool log)."""
    client = client or OpenAI()  # reads OPENAI_API_KEY from the environment
    counties = sorted(data["county"].unique())
    messages = [{"role": "system", "content": system_prompt(counties)},
                *history,
                {"role": "user", "content": question}]
    maps, log = [], []

    for _ in range(MAX_TOOL_ROUNDS):
        response = client.chat.completions.create(
            model=MODEL, messages=messages, tools=TOOLS, temperature=0,
        )
        message = response.choices[0].message
        if not message.tool_calls:
            return message.content, maps, log

        # Keep the LLM's tool request in the conversation, then add each result.
        messages.append(message.model_dump(exclude_none=True))
        for call in message.tool_calls:
            args = json.loads(call.function.arguments)
            result, map_request = run_tool(call.function.name, args, data)
            log.append({"tool": call.function.name, "args": args, "result": result})
            if map_request and map_request not in maps:  # same map once
                maps.append(map_request)
            messages.append({"role": "tool", "tool_call_id": call.id,
                             "content": json.dumps(result)})

    return "Sorry, I could not finish answering this question.", maps, log
