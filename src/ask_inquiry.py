"""Asks a question in the terminal, reviews its interpretation, and saves the inquiry if confirmed."""

from pathlib import Path
from uuid import uuid4

from .causal_inquiry import (
    build_fd001_causal_inquiry,
    measurement_details,
    save_causal_inquiry,
    validate_causal_inquiry
)
from .question_intake import SUPPORTED_KEYS, check_proposal, interpret_question

# Builds a record from a question whose interpretation the user accepted.
def build_confirmed_inquiry(question, proposal):
    proposal = check_proposal(proposal)

    if proposal["action"] != "inquiry" or not question.strip():
        raise ValueError("A confirmed directional question is required.")
    
    # Llama gives us P30/T30. The existing builder takes catalog keys.
    key_for = {measurement_details(key)["symbol"]: key for key in SUPPORTED_KEYS}
    inquiry = build_fd001_causal_inquiry(
        candidate_source = key_for[proposal["source"]],
        target = key_for[proposal["target"]]
    )

    # Preserves the user's wording rather than the builder's example sentence.
    inquiry["question"] = question.strip()

    # Different questions about the same pair should not overwrite each other.
    inquiry["inquiry_id"] = f"FD001-{uuid4().hex}"
    inquiry["selection_reason"] = (
        "The user confirmed these roles as the intended meaning of the question. "
        "Confirmation does not establish a causal relationship."
    )

    validate_causal_inquiry(inquiry)
    return inquiry

def main():
    print("Ask a directional FD001 question about P30 and T30.")
    print("This prototype records the question. It does not estimate an effect.")

    # Allows a user to rephrase within the same session.
    while True: 
        question = input("Your question (or 'quit'): ").strip()

        if question.lower() == "quit":
            return
        
        try:
            proposal = interpret_question(question)

            if proposal["action"] == "clarify":
                print("Please clarify the two measurements and which might affect which.")
                continue

            if proposal["action"] == "unsupported":
                print("That request is outside this prototype. No inquiry was saved.")
                continue

            print(f"Your question: {question}")
            print(f"Possible influence: {proposal['source']}")
            print(f"Possible affected measurement: {proposal['target']}")

            if input("Is that what you meant? [y/N] ").strip().lower() != "y":
                print("Not saved. You can rephrase the question.")
                continue

            inquiry = build_confirmed_inquiry(question, proposal)
            folder = Path(__file__).resolve().parents[1] / "data" / "exports" / "user_inquiries"
            destination = folder / f"{inquiry['inquiry_id']}.json"
            
            save_causal_inquiry(inquiry, destination)
            print(f"Saved: {destination}")
            print(f"Analysis status: {inquiry['analysis']['status']}")

            return
        
        except ValueError as exc:
            print(f"No inquiry saved: {exc}")
        except (RuntimeError, OSError) as exc:
            print(f"Could not complete the request: {exc}")
            return
        
if __name__ == "__main__":
    main()