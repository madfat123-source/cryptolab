# Parameter registry

cryptolab/ui/parameters.py owns the typed Parameter schema and the field renderer.
Each entry has a stable ID, label, type, default, optional numeric bounds and
step, units, a tooltip, explanation and a related article. Applicable complex
settings can add directional effects, examples and constraints. Number inputs
accept exact typed values. The research split narrows the Validation range
dynamically to leave a Test partition.

To introduce a setting, register it beside related inputs, describe the actual
engine calculation or constraint, and add an article (or link an existing
one). Use field(id) inside a page. With a draft, use a separate scope. Map the
persisted value in models.analysis_arguments or the corresponding study call.
Ensure the exported configuration contains the resolved value and test its
default. For a report metric, use help_button and link the article that explains
units, denominator and interpretation.

The help trigger displays a short tooltip on hover/focus. Activate it to open
the right-side drawer, whose article link opens the knowledge base. The native
dialog closes on Escape and the small focus bridge restores the initiating
button. Diagnostic explanations are authored in-repo; they are not generated
from exchange responses.
