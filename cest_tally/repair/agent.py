"""Repair agent. Two actions: re-read part of the image, or re-ask the model for one field.

Limits: at most 3 attempts; cost <= repair_cost_multiplier x the first extraction.
New values must be traceable to the document. Printed errors are flagged, not "fixed".
User-corrected values are never sent to the agent. Keep the best version
(fewest failed checks).
"""


def repair(state: dict) -> dict:
    # TODO: pick failing checks, choose an action, apply, return updated fields.
    return {"repair_attempts": state.get("repair_attempts", 0) + 1}
