"""AI Manager: turns buyer prose into criteria and explains search results with Gemini.

Layer 2 of the pipeline. No printing and no business rules live here.

Part 2 (OOP) version, split into folders:
    clients/   AIClient (ABC) -> GeminiClient, FakeClient
    helpers/   JsonReply          - pulls a JSON object out of model text
    steps/     AIStep (ABC)       -> ParseStep, AnalysisStep (template method)
    search/    search_listing_with_gemini, ListingFinder (find_listings, fallback_listing_url)
    manager/   AIManager          - what main.py and app.py call

This file re-exports everything, so `from ai_manager import AIManager, GeminiClient`
works exactly as before.
"""
from .constants import BINDING_CHOICES, CRITERION_NAMES, logger
from .clients import AIClient, FakeClient, GeminiClient
from .helpers import JsonReply
from .steps import AIStep, AnalysisStep, ParseStep
from .search import ListingFinder, search_listing_with_gemini
from .manager import AIManager

__all__ = [
    "CRITERION_NAMES", "BINDING_CHOICES", "logger",
    "AIClient", "GeminiClient", "FakeClient",
    "JsonReply",
    "AIStep", "ParseStep", "AnalysisStep",
    "ListingFinder", "search_listing_with_gemini",
    "AIManager",
]
