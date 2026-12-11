"""Interprets an FD001 question."""

import json
from urllib.error import URLError
from urllib.request import Request, urlopen

from .causal_inquiry import measurement_details

MODEL = "llama3.2:3b"
CHAT_URL = "http://127.0.0.1:11434/api/chat"

# Limits the first release.
SUPPORTED_KEYS = ("hpc_exit_total_pressure", "hpc_exit_temperature")
ACTIONS = ("inquiry", "clarify", "unsupported")

RULES = """
Interpret the user's question about NASA C-MAPSS FD001 sensors.
Your job is to identify what the user is asking, not to answer the question.
Return only a JSON object with three fields: "action", "source", and "target".

Choose the action using these rules:

1. Use "unsupported" if the user requests a prediction, a what-if simulation,
   or maintenance advice, or explicitly asks about a sensor outside the
   supplied catalog. Leave both "source" and "target" empty.

2. Use "inquiry" only if the user names two different supported measurements
   and the wording indicates which one might influence the other.
   The "source" is the possible influence. The "target" is the measurement
   that might be affected. Use their exact symbols from the supplied catalog.
   These roles describe the user's question, not an established causal effect.

3. Use "clarify" if the question may be in scope but a measurement or its role
   is unclear. If the user only asks whether two measurements are related,
   associated, or correlated, they have not specified a direction.
   Leave both "source" and "target" empty. Do not guess from the order in
   which the measurements are mentioned.

Examples:

Question: Are P30 and T30 related?
Return: {"action": "clarify", "source": "", "target": ""}

Question: Could T30 be affected by P30?
Return: {"action": "inquiry", "source": "P30", "target": "T30"}

Question: Could P30 be affected by T30?
Return: {"action": "inquiry", "source": "T30", "target": "P30"}

Question: Predict the remaining useful life of this engine.
Return: {"action": "unsupported", "source": "", "target": ""}
"""

# Defines the fields and values the model is allowed to return.
def make_schema():
    symbols = [measurement_details(key)["symbol"] for key in SUPPORTED_KEYS]
    sensor_field = {"type": "string", "enum": ["", *symbols]}
    
    return {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": list(ACTIONS)},
            "source": sensor_field,
            "target": sensor_field
        },
        "required": ["action", "source", "target"],
        "additionalProperties": False
    }

# Sends the question to local ollama and decodes the suggested roles.
def ask_llama(question):
    catalog = [measurement_details(key) for key in SUPPORTED_KEYS]
    schema = make_schema()

    # Supplies our team's definitions instead of relying on the model's memory.
    instructions = (
        RULES + "\nCatalog: " + json.dumps(catalog) + "\nReturn JSON matching: " + json.dumps(schema)
    )
    
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": question}
        ],
        "format": schema,
        "stream": False,
        "options": {"temperature": 0}  # Reduces variation.
    }
    
    request = Request(
        CHAT_URL,
        data = json.dumps(payload).encode("utf-8"),
        headers = {"Content-Type": "application/json"}
    )
    
    try:
        with urlopen(request, timeout = 120) as response:
            envelope = json.load(response)
        # The server response contains a second JSON document as text.
        return json.loads(envelope["message"]["content"])

    except (URLError, OSError) as exc:
        raise RuntimeError(f"Could not complete the local Ollama request: {exc}") from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Ollama returned an unreadable interpretation.") from exc
    
# Checks the model's output before allowing any inquiry to be built.
def check_proposal(proposal):
    if not isinstance(proposal, dict) or set(proposal) != {"action", "source", "target"}:
        raise ValueError("Expected exactly action, source, and target.")
    if not all(isinstance(value, str) for value in proposal.values()):
        raise ValueError("All three fields must contain text.")
    
    action = proposal["action"]
    source = proposal["source"]
    target = proposal["target"]
    symbols = {measurement_details(key)["symbol"] for key in SUPPORTED_KEYS}

    if action not in ACTIONS:
        raise ValueError("Unknown action.")
    if action == "inquiry":
        if source not in symbols or target not in symbols or source == target:
            raise ValueError("A directional inquiry needs two different supported measurements.")
    elif source or target:
        raise ValueError("An unresolved question must not assign sensor roles.")
    
    return proposal

# Rejects empty input, obtains a proposal, and checks it.
def interpret_question(question, ask = ask_llama):
    question = question.strip()
    
    if not question:
        raise ValueError("Please enter a question.")
    
    return check_proposal(ask(question))