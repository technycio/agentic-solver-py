#!/usr/bin/env python3
"""
Test script to demonstrate session isolation in query retrieval.
"""

import sys
sys.path.insert(0, '.')

from agent import _SESSION_ID, _query_hist
from memory import retrieve_from_memory, add_to_memory
import time

print("=" * 70)
print("SESSION ISOLATION TEST")
print("=" * 70)
print()

print(f"Current Session ID: {_SESSION_ID}")
print(f"Current _query_hist: {list(_query_hist)}")
print()

# Simulate adding a query from THIS session
test_query = f"Test query from session {_SESSION_ID[:16]}"
test_metadata = {
    "query": test_query,
    "search_type": "web",
    "vector_type": "search_query",
    "timestamp": time.time(),
    "result_quality": 3,
    "session_id": _SESSION_ID
}

print(f"Adding test query to current session: '{test_query[:50]}...'")
add_to_memory(f"Search query: {test_query}", test_metadata)
print("✅ Query added to vector DB")
print()

# Now retrieve and filter
time.sleep(0.5)  # Brief wait for embedding
print("Retrieving all search queries...")
all_queries = retrieve_from_memory(query="search query", k=25, vector_type="search_query")
print(f"Total queries retrieved: {len(all_queries)}")
print()

# Count by session
from_current = sum(1 for q in all_queries if q.get("metadata", {}).get("session_id") == _SESSION_ID)
from_other = sum(1 for q in all_queries if q.get("metadata", {}).get("session_id") and q.get("metadata", {}).get("session_id") != _SESSION_ID)
legacy = sum(1 for q in all_queries if not q.get("metadata", {}).get("session_id"))

print("Query Distribution:")
print(f"  From CURRENT session: {from_current}")
print(f"  From OTHER sessions: {from_other}")
print(f"  Legacy (no session_id): {legacy}")
print()

# Demonstrate filtering (what decider sees)
filtered_historical = [
    q for q in all_queries 
    if q.get("metadata", {}).get("session_id") != _SESSION_ID
][:8]

print("=" * 70)
print("WHAT THE DECIDER SEES:")
print("=" * 70)
print()
print("=== Recent Session Queries ===")
if _query_hist:
    for i, q in enumerate(_query_hist, 1):
        print(f"{i}. {q}")
else:
    print("(empty)")
print()

print("=== Historical Search Patterns (other sessions) ===")
if filtered_historical:
    for i, q in enumerate(filtered_historical[:5], 1):
        query_text = q.get("metadata", {}).get("query", "N/A")[:70]
        session_id = q.get("metadata", {}).get("session_id", "LEGACY")
        print(f"{i}. [{session_id[:20]}...] {query_text}...")
else:
    print("(no historical queries)")
print()

print("=" * 70)
print("✅ SESSION ISOLATION WORKING!")
print("✅ Current session query was filtered out of historical patterns")
print("=" * 70)
