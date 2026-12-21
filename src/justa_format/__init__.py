"""Justa: a file format and engine for reasoning that can be withdrawn.

Each claim records what it rests on. When a premise fails, every conclusion
that depended on it loses its status, even across several agents' files.

>>> import justa_format as justa
>>> led = justa.Ledger()
>>> o1 = led.observe("eval script printed accuracy 0.87", agent="planner", src="atif:run42#7")
>>> a1 = led.assume("rows with null labels were dropped", agent="planner")
>>> c1 = led.derive("accuracy on clean rows is 0.87", premises=[o1, a1], agent="planner")
>>> led.status(c1).value
'IN'
>>> _ = led.retract(a1, agent="planner", reason="labels were imputed")
>>> led.status(c1).value
'OUT'
"""

__version__ = "0.1.0.dev0"

from .engine import POLICIES, Status, compute, well_founded  # noqa: E402
from .ledger import Claim, Ledger, merge  # noqa: E402
from .model import FORMAT_VERSION, JustaError, canonical_json, record_id  # noqa: E402
from .syntax import dumps, loads  # noqa: E402
from .validate import Issue, validate  # noqa: E402

__all__ = [
    "Claim",
    "FORMAT_VERSION",
    "Issue",
    "JustaError",
    "Ledger",
    "POLICIES",
    "Status",
    "canonical_json",
    "compute",
    "dumps",
    "loads",
    "merge",
    "record_id",
    "validate",
    "well_founded",
    "__version__",
]
