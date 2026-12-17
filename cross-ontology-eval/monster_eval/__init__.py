"""Deterministic infrastructure for evaluating D&D 3.5e -> PF2e statblock conversions.

The D&D 3.5e records are conversion inputs/provenance only.  Reference truth is
always the official Pathfinder 2e record paired through the configured
``best_guess`` correspondence list.
"""

from __future__ import annotations

__version__ = "0.1.0"
CODE_VERSION = __version__
