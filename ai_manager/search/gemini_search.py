"""search_listing_with_gemini: ask Gemini (with Google Search on) for one listing page.

GeminiClient.search_listing calls this function, so the search code lives here
with the rest of the search feature.
"""
from typing import Optional


def search_listing_with_gemini(api_key: str, model_name: str, prompt: str
                               ) -> tuple[Optional[str], Optional[str]]:
    """Return (url, error): the real address of one PropertyGuru or 99.co listing page."""
    api_key = api_key.strip()
    if not api_key:
        return None, "GEMINI_API_KEY is not set."
    try:
        import urllib.request
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0,
            ),
        )
        meta = response.candidates[0].grounding_metadata if response.candidates else None
        for chunk in (meta.grounding_chunks or []) if meta else []:
            if not (chunk.web and chunk.web.uri):
                continue
            try:
                with urllib.request.urlopen(chunk.web.uri, timeout=10) as page:
                    real_url = page.geturl()       # the address after the redirect
            except Exception:
                continue
            if "propertyguru.com.sg/listing/" in real_url or "99.co/singapore/sale/property/" in real_url:
                return real_url, None
    except Exception as error:
        return None, f"Listing search error: {error}"
    return None, "no listing found"
