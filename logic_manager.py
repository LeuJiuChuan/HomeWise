"""Logic Manager: validates AI-parsed criteria and applies the business rules.

Layer 3 of the pipeline. Pure functions only: no printing, no files, no API calls.
Rules are evaluated in order; the first match sets the label, flags accumulate.
"""
