"""ListingFinder: turns comparable sales into listing links (find_listings + fallback_listing_url)."""
from typing import Optional
from urllib.parse import urlencode

from ..clients.ai_client import AIClient


class ListingFinder:
    """Finds a for-sale listing like each recent sale. Uses the AIManager's client (association)."""

    def __init__(self, client: AIClient):
        self._client = client

    @staticmethod
    def build_prompt(sale: dict) -> str:
        """The search request sent to the client for one comparable sale."""
        return (
            f"Find one HDB resale flat currently for sale in Singapore on PropertyGuru or 99.co "
            f"similar to: {sale.get('flat_type', '')} in {sale.get('town', '')}, "
            f"near block {sale.get('block', '')} {sale.get('street_name', '')}, "
            f"about {sale.get('floor_area_sqm', '')} sqm. Return the direct listing page."
        )

    @staticmethod
    def fallback_listing_url(sale: dict) -> str:
        """Free fallback: PropertyGuru search results for HDB flats on the same street and flat type."""
        words = f"{sale.get('street_name', '')} {sale.get('flat_type', '')}".strip()
        query = urlencode({"market": "residential", "listing_type": "sale",
                           "property_type": "H", "freetext": words or sale.get("town", "")})
        return f"https://www.propertyguru.com.sg/property-for-sale?{query}"

    def find_listings(self, comparables: list[dict], count: int = 3) -> list[Optional[str]]:
        """Return up to `count` listing URLs (or None) similar to the newest comparable sales."""
        listings = []
        for sale in comparables[:count]:
            url, error = self._client.search_listing(self.build_prompt(sale))
            if error:
                print("LISTING ERROR:", error)      # temporary, to debug; SUGGESTED FIX: see README
            listings.append(url or self.fallback_listing_url(sale))
        while len(listings) < count:
            listings.append(None)
        return listings
