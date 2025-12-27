# RENAME FILE TO tavily.py when you make the shift
# pip install tavily-python
import os
import time
from typing import Any
from dotenv import load_dotenv

from tavily import TavilyClient
from constants import WEB_SEARCH_TOP_K

# Conditional import for optional ascii_art module
ascii_art: Any = None
HAS_ASCII_ART = False
try:
    import ascii_art as _ascii_art
    ascii_art = _ascii_art
    HAS_ASCII_ART = True
except ImportError:
    pass

load_dotenv()

TAVILY_KEY = os.getenv("TAVILY_API_KEY", "")
TOPK = int(os.getenv("WEB_TOPK", str(WEB_SEARCH_TOP_K)))

client = TavilyClient(api_key=TAVILY_KEY) if TAVILY_KEY else None

def web_brief(query: str) -> str:
    """
    Return a comprehensive WebBrief using Tavily advanced search.
    Provides synthesized answer and detailed content chunks for rich agent context.
    Uses the query as-is for domain-agnostic research.
    """
    if not client or not query:
        return ""
    try:
        start_time = time.time()
        response = client.search(
            query=query,
            search_depth="advanced",
            max_results=TOPK,
            include_answer="advanced",
            include_raw_content=False,
            chunks_per_source=2
        )
        duration = time.time() - start_time
        print("[TAVILY_RAW]", response)
        results = response.get("results", [])[:TOPK]
        
        # Beautiful ASCII web search notification
        try:
            if HAS_ASCII_ART:
                ascii_art.web_search(query, len(results), duration)
        except Exception:
            pass  # Don't let ASCII issues break search

        # Build formatted response with synthesized answer and content chunks
        formatted_parts = []
        
        # Add the synthesized answer first (main context)
        answer = response.get("answer")
        if answer:
            formatted_parts.append(f"**Summary:**\n{answer}\n")
        
        # Add content from results (supporting context with full paragraphs)
        for r in results:
            content = r.get('content', '')
            if content:
                # Keep content as full paragraphs, no sentence splitting
                formatted_parts.append(f"{content}\n")
        
        return "\n".join(formatted_parts)
    except Exception as e:
        return f"_Error fetching from Tavily: {e}_"
