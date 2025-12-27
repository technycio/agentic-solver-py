"""
Side-by-side comparison of different Tavily configurations
Shows the practical differences in response data and metadata
"""

import requests
import json

API_KEY = "<your-Tavily-api-key-here>"
BASE_URL = "https://api.tavily.com/search"

def make_request(config_name: str, config: dict) -> dict:
    """Make a Tavily Search request"""
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(BASE_URL, headers=headers, json=config, timeout=30)
        if response.status_code == 200:
            return {"config": config_name, "data": response.json(), "error": None}
        else:
            return {"config": config_name, "data": None, "error": f"Status {response.status_code}"}
    except Exception as e:
        return {"config": config_name, "data": None, "error": str(e)}

def get_response_summary(result: dict) -> dict:
    """Extract key metrics from response"""
    if result["error"]:
        return {"error": result["error"]}
    
    data = result["data"]
    
    answer = data.get("answer")
    answer_length = len(answer) if answer else 0
    
    summary = {
        "config": result["config"],
        "response_time": data.get("response_time"),
        "has_answer": "answer" in data and answer is not None,
        "answer_length": answer_length,
        "results_count": len(data.get("results", [])),
        "avg_content_length": 0,
        "has_raw_content": False,
        "total_response_size": len(json.dumps(data))
    }
    
    # Calculate average content length
    results = data.get("results", [])
    if results:
        content_lengths = [len(r.get("content", "")) for r in results]
        summary["avg_content_length"] = sum(content_lengths) // len(content_lengths)
        summary["has_raw_content"] = "raw_content" in results[0]
    
    return summary

def compare_configurations():
    """Compare different configurations side-by-side"""
    
    query = "What are the health benefits of regular exercise?"
    
    configs = {
        "1_minimal": {
            "query": query,
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": False,
            "include_raw_content": False
        },
        "2_basic_answer": {
            "query": query,
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,
            "include_raw_content": False
        },
        "3_advanced_answer": {
            "query": query,
            "search_depth": "advanced",
            "max_results": 3,
            "include_answer": "advanced",
            "include_raw_content": False,
            "chunks_per_source": 2
        },
        "4_with_raw_content": {
            "query": query,
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,
            "include_raw_content": "markdown"
        }
    }
    
    print("="*80)
    print("TAVILY SEARCH CONFIGURATION COMPARISON")
    print("="*80)
    print(f"\nTest Query: '{query}'")
    print("\n" + "="*80 + "\n")
    
    results = []
    for config_name, config in configs.items():
        print(f"Testing {config_name}...")
        result = make_request(config_name, config)
        results.append(result)
        
        if result["error"]:
            print(f"  ❌ Error: {result['error']}\n")
        else:
            summary = get_response_summary(result)
            print(f"  ✅ Response time: {summary['response_time']}s")
            print(f"     Has answer: {summary['has_answer']}")
            print(f"     Response size: {summary['total_response_size']:,} bytes\n")
    
    # Print comparison table
    print("\n" + "="*80)
    print("COMPARISON SUMMARY")
    print("="*80 + "\n")
    
    summaries = [get_response_summary(r) for r in results if not r["error"]]
    
    # Print table header
    print(f"{'Config':<20} {'Time(s)':<10} {'Answer':<8} {'AnswLen':<10} {'Results':<10} {'Size(KB)':<10} {'Credits':<10}")
    print("-" * 100)
    
    for summary in summaries:
        config = summary["config"]
        time_val = f"{summary['response_time']:.2f}" if summary['response_time'] else "N/A"
        has_ans = "✓" if summary['has_answer'] else "✗"
        ans_len = summary['answer_length']
        results_count = summary['results_count']
        size_kb = f"{summary['total_response_size'] / 1024:.1f}"
        
        # Estimate credits
        credits = "2" if "advanced" in config else "1"
        
        print(f"{config:<20} {time_val:<10} {has_ans:<8} {ans_len:<10} {results_count:<10} {size_kb:<10} {credits:<10}")
    
    # Print detailed comparison
    print("\n\n" + "="*80)
    print("DETAILED COMPARISON")
    print("="*80)
    
    for result in results:
        if result["error"]:
            continue
            
        print(f"\n{'─'*80}")
        print(f"CONFIG: {result['config']}")
        print(f"{'─'*80}")
        
        data = result["data"]
        
        # Show answer if present
        if "answer" in data and data["answer"]:
            answer = data["answer"]
            print(f"\n📝 ANSWER ({len(answer)} chars):")
            print(f"   {answer[:200]}{'...' if len(answer) > 200 else ''}")
        else:
            print(f"\n📝 ANSWER: None")
        
        # Show first result
        if data.get("results"):
            first_result = data["results"][0]
            print(f"\n📚 FIRST RESULT:")
            print(f"   Title: {first_result.get('title', 'N/A')[:60]}")
            print(f"   Score: {first_result.get('score', 'N/A')}")
            print(f"   Content length: {len(first_result.get('content', ''))} chars")
            
            if "raw_content" in first_result:
                print(f"   Raw content length: {len(first_result.get('raw_content', ''))} chars")
                print(f"   ⚠️  Includes full page HTML/markdown")
            
            # Show content preview
            content = first_result.get("content", "")
            if content:
                print(f"\n   Content preview:")
                print(f"   {content[:150]}...")
    
    # Print recommendations
    print("\n\n" + "="*80)
    print("RECOMMENDATIONS")
    print("="*80)
    
    print("""
    Based on the comparison above:
    
    🎯 FOR AI AGENTS (Question-based queries):
    
    ✅ USE: 2_basic_answer
       • Includes direct answer to the question
       • Compact response size
       • Fast response time (1-2s)
       • Only 1 credit per request
       • Perfect for most use cases
    
    ⭐ USE: 3_advanced_answer (when quality matters)
       • More detailed and accurate answer
       • Better source relevancy
       • Chunked content for better snippets
       • 2 credits per request
       • Use for complex/critical queries
    
    ⚠️  AVOID: 1_minimal
       • No answer provided
       • You'd need to parse content yourself
       • Not optimal for question answering
    
    ❌ AVOID: 4_with_raw_content (unless specifically needed)
       • Massively larger response size (10-50x)
       • Slower response time
       • Full HTML/markdown you probably don't need
       • Only use if you need to analyze full pages
    
    💡 CONCLUSION:
       Start with 2_basic_answer for 90% of queries.
       Upgrade to 3_advanced_answer when accuracy is critical.
       Never use raw_content unless you specifically need full page content.
    """)

if __name__ == "__main__":
    compare_configurations()
