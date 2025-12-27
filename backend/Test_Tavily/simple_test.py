"""
Simple Tavily Search Test - Optimal Configuration for AI Agents
This demonstrates the recommended configuration for question-based queries
"""

import requests
import json

API_KEY = "<your-Tavily-api-key-here>"

def tavily_search_optimal(query: str, advanced: bool = False):
    """
    Optimal Tavily Search configuration for AI agents
    
    Args:
        query: The question to search for
        advanced: If True, uses advanced search (2 credits) for better quality
                  If False, uses basic search (1 credit) for speed
    
    Returns:
        Clean response with answer and relevant content snippets
    """
    
    if advanced:
        # BEST QUALITY - 2 credits per request
        config = {
            "query": query,
            "search_depth": "advanced",
            "max_results": 3,
            "include_answer": "advanced",  # More detailed answer
            "include_raw_content": False,   # No metadata overhead
            "chunks_per_source": 2          # Relevant content chunks
        }
    else:
        # FAST & CHEAP - 1 credit per request
        config = {
            "query": query,
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,         # Quick answer
            "include_raw_content": False    # No metadata overhead
        }
    
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    response = requests.post(
        "https://api.tavily.com/search",
        headers=headers,
        json=config
    )
    
    if response.status_code == 200:
        return response.json()
    else:
        return {"error": response.status_code, "message": response.text}


def print_clean_results(result: dict):
    """Print results in a clean, readable format"""
    if result.get("error"):
        print(f"❌ Error: {result['message']}")
        return
    
    print("\n" + "="*80)
    print(f"QUERY: {result['query']}")
    print("="*80)
    
    # Print answer (main response for AI)
    if "answer" in result:
        print(f"\n📝 ANSWER:\n{result['answer']}")
    
    # Print source information
    print(f"\n📚 SOURCES ({len(result.get('results', []))} results):")
    for i, source in enumerate(result.get('results', []), 1):
        print(f"\n{i}. {source.get('title', 'N/A')}")
        print(f"   URL: {source.get('url', 'N/A')}")
        print(f"   Score: {source.get('score', 'N/A')}")
        # Show content preview
        content = source.get('content', '')
        if content:
            preview = content[:200] + "..." if len(content) > 200 else content
            print(f"   Content: {preview}")
    
    print(f"\n⏱️  Response Time: {result.get('response_time', 'N/A')}s")
    print("="*80)


if __name__ == "__main__":
    print("""
    ╔════════════════════════════════════════════════════════════════════╗
    ║     TAVILY SEARCH - SIMPLE TEST (OPTIMAL CONFIG)                  ║
    ╚════════════════════════════════════════════════════════════════════╝
    """)
    
    # Test with basic search (1 credit) - RECOMMENDED FOR MOST USE CASES
    print("\n🔍 Testing BASIC search (1 credit)...")
    query1 = "What is machine learning?"
    result1 = tavily_search_optimal(query1, advanced=False)
    print_clean_results(result1)
    
    # Test with advanced search (2 credits) - Use for better quality when needed
    print("\n\n🔍 Testing ADVANCED search (2 credits)...")
    query2 = "How does quantum computing work?"
    result2 = tavily_search_optimal(query2, advanced=True)
    print_clean_results(result2)
    
    print("""
    
    ╔════════════════════════════════════════════════════════════════════╗
    ║                         RECOMMENDATIONS                            ║
    ╚════════════════════════════════════════════════════════════════════╝
    
    For AI agents with question-based queries:
    
    ✅ RECOMMENDED (Basic Search - 1 credit):
       • Fast responses (typically < 2 seconds)
       • Direct answer included
       • Relevant content snippets
       • Minimal metadata overhead
       • Cost-effective for high-volume usage
    
    ⭐ PREMIUM (Advanced Search - 2 credits):
       • Better result relevancy
       • More detailed answers
       • Chunked content (better snippets)
       • Use when accuracy is critical
    
    ❌ AVOID:
       • include_raw_content=True unless you need full HTML/markdown
       • High max_results (3-5 is optimal for AI agents)
       • Requesting unnecessary metadata
    
    💡 TIP: Start with basic search and upgrade to advanced only if you
            need higher accuracy for specific queries.
    """)
