"""Two agents share a ledger through JSON tool calls; no model is needed to run this.

The planner draws a conclusion. The checker later rebuts one assumption, and
the planner gets feedback about every claim that no longer holds.

    python examples/two_agents.py
"""

import sys

from justa_format import Ledger
from justa_format.agents import AgentSession, feedback

sys.stdout.reconfigure(encoding="utf-8")  # the why tree uses box-drawing characters

ledger = Ledger()
planner = AgentSession(ledger, "planner")
checker = AgentSession(ledger, "checker")

# In a real system these calls come from an LLM's tool-call output.
planner.handle("observe", {"text": "eval script printed accuracy 0.87", "src": "atif:run42#7"})
planner.handle("observe", {"text": "baseline accuracy is 0.81", "src": "atif:run42#9"})
planner.handle("assume", {"text": "rows with null labels were dropped"})
planner.handle("derive", {"text": "accuracy on clean rows is 0.87", "premises": ["o1", "a1"], "rule": "compute"})
planner.handle("derive", {"text": "the model beats the baseline", "premises": ["c1", "o2"], "rule": "compare"})

before = ledger.statuses()
checker.handle("observe", {"text": "commit 3f9c fills null labels with the mode", "src": "git:3f9c"})
checker.handle("challenge", {"target": "a1", "with": "o3", "mode": "rebut"})

print("Feedback to the planner:")
for message in feedback(ledger, before):
    print("  " + message)
print()
print(ledger.why("c2"))
print()
print(ledger.to_text())
