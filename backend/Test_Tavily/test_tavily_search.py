"""
Tavily Search API Testing Script
Tests different configurations to find optimal settings for AI agent question-answering
"""

import requests
import json
import time
from typing import Dict, Any, List
from datetime import datetime

# API Configuration
API_KEY = "<your-Tavily-api-key-here>"
BASE_URL = "https://api.tavily.com"
HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

# Test queries (question-based, typical for AI agents)
TEST_QUERIES = [
    "What is the capital of France?",
    "How does photosynthesis work?",
    "Who invented the telephone?",
    "What are the benefits of exercise?",
    "When was the Eiffel Tower built?"
]


def make_search_request(query: str, config: Dict[str, Any]) -> Dict[str, Any]:
    """Make a search request with the given configuration"""
    payload = {
        "query": query,
        **config
    }
    
    try:
        start_time = time.time()
        response = requests.post(
            f"{BASE_URL}/search",
            headers=HEADERS,
            json=payload,
            timeout=30
        )
        elapsed_time = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            data['_elapsed_time'] = elapsed_time
            return data
        else:
            return {
                "error": True,
                "status_code": response.status_code,
                "message": response.text
            }
    except Exception as e:
        return {
            "error": True,
            "message": str(e)
        }


def extract_relevant_content(result: Dict[str, Any], config_name: str) -> Dict[str, Any]:
    """Extract only the most relevant content from results"""
    if result.get("error"):
        return result
    
    extracted = {
        "config": config_name,
        "query": result.get("query"),
        "elapsed_time": result.get("_elapsed_time"),
        "response_time": result.get("response_time"),
    }
    
    # Include answer if present
    if "answer" in result:
        extracted["answer"] = result["answer"]
    
    # Include simplified results (content only)
    if "results" in result:
        extracted["results_count"] = len(result["results"])
        extracted["results"] = [
            {
                "title": r.get("title"),
                "url": r.get("url"),
                "content": r.get("content", "")[:300] + "..." if len(r.get("content", "")) > 300 else r.get("content", ""),
                "score": r.get("score")
            }
            for r in result["results"]
        ]
    
    return extracted


def test_configuration(config_name: str, config: Dict[str, Any], query: str) -> Dict[str, Any]:
    """Test a specific configuration"""
    print(f"\n{'='*80}")
    print(f"Testing: {config_name}")
    print(f"Query: {query}")
    print(f"Config: {json.dumps(config, indent=2)}")
    print(f"{'='*80}")
    
    result = make_search_request(query, config)
    extracted = extract_relevant_content(result, config_name)
    
    # Print summary
    if not extracted.get("error"):
        print(f"\n✅ Success!")
        print(f"Response Time: {extracted.get('response_time', 'N/A')}s")
        print(f"Elapsed Time: {extracted.get('elapsed_time', 'N/A'):.2f}s")
        
        if "answer" in extracted and extracted["answer"]:
            answer_text = extracted['answer']
            preview = answer_text[:200] + "..." if len(answer_text) > 200 else answer_text
            print(f"\nAnswer: {preview}")
        
        print(f"\nResults Count: {extracted.get('results_count', 0)}")
        
        if extracted.get("results"):
            print("\nTop Result:")
            top = extracted["results"][0]
            print(f"  Title: {top.get('title')}")
            print(f"  Score: {top.get('score')}")
            content = top.get('content', '')
            preview = content[:150] + "..." if len(content) > 150 else content
            print(f"  Content Preview: {preview}")
    else:
        print(f"\n❌ Error: {extracted.get('message')}")
    
    return extracted


def run_comprehensive_tests():
    """Run comprehensive tests comparing different configurations"""
    
    # Test Configurations - Optimized for AI agents with question-based queries
    test_configs = {
        # Basic configurations
        "1_basic_minimal": {
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": False,
            "include_raw_content": False
        },
        
        "2_basic_with_answer": {
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,  # Quick answer
            "include_raw_content": False
        },
        
        "3_basic_more_results": {
            "search_depth": "basic",
            "max_results": 5,
            "include_answer": True,
            "include_raw_content": False
        },
        
        # Advanced configurations (2 credits per request)
        "4_advanced_with_answer": {
            "search_depth": "advanced",
            "max_results": 3,
            "include_answer": True,
            "include_raw_content": False,
            "chunks_per_source": 2  # Available only in advanced
        },
        
        "5_advanced_detailed": {
            "search_depth": "advanced",
            "max_results": 5,
            "include_answer": "advanced",  # More detailed answer
            "include_raw_content": False,
            "chunks_per_source": 3
        },
        
        # Content-heavy configurations (if you need full content)
        "6_basic_with_content": {
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,
            "include_raw_content": True  # Returns markdown content
        },
        
        "7_advanced_full": {
            "search_depth": "advanced",
            "max_results": 3,
            "include_answer": "advanced",
            "include_raw_content": "markdown",
            "chunks_per_source": 3
        },
        
        # Optimal for AI agents (recommended)
        "8_optimal_fast": {
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,
            "include_raw_content": False,
            "topic": "general"
        },
        
        "9_optimal_quality": {
            "search_depth": "advanced",
            "max_results": 3,
            "include_answer": "advanced",
            "include_raw_content": False,
            "chunks_per_source": 2,
            "topic": "general"
        }
    }
    
    all_results = {}
    
    # Use first test query for comprehensive testing
    test_query = TEST_QUERIES[0]
    
    print("\n" + "="*80)
    print(f"COMPREHENSIVE TAVILY SEARCH API TESTING")
    print(f"Testing with query: '{test_query}'")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print("="*80)
    
    for config_name, config in test_configs.items():
        result = test_configuration(config_name, config, test_query)
        all_results[config_name] = result
        time.sleep(1)  # Rate limiting
    
    # Save results to file
    output_file = f"tavily_test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(all_results, f, indent=2)
    
    print(f"\n\n{'='*80}")
    print(f"📊 RESULTS SAVED TO: {output_file}")
    print(f"{'='*80}")
    
    # Print summary comparison
    print_comparison_summary(all_results)
    
    return all_results


def print_comparison_summary(results: Dict[str, Any]):
    """Print a comparison summary of all configurations"""
    print("\n\n" + "="*80)
    print("COMPARISON SUMMARY")
    print("="*80)
    
    print(f"\n{'Config':<25} {'Time(s)':<10} {'Results':<10} {'Has Answer':<12} {'Credits':<10}")
    print("-" * 80)
    
    for config_name, result in results.items():
        if not result.get("error"):
            time_taken = result.get('response_time', 'N/A')
            results_count = result.get('results_count', 0)
            has_answer = '✓' if 'answer' in result else '✗'
            
            # Estimate credits based on config
            config_num = config_name.split('_')[0]
            if 'advanced' in config_name.lower():
                credits = "2"
            else:
                credits = "1"
            
            print(f"{config_name:<25} {str(time_taken):<10} {results_count:<10} {has_answer:<12} {credits:<10}")
        else:
            print(f"{config_name:<25} {'ERROR':<10} {'-':<10} {'-':<12} {'-':<10}")
    
    print("\n" + "="*80)
    print("RECOMMENDATIONS FOR AI AGENTS:")
    print("="*80)
    print("""
For question-based queries with minimal metadata:

1. FASTEST & CHEAPEST (1 credit):
   Config: 8_optimal_fast
   - Basic search depth
   - Include answer for direct responses
   - 3 results for context
   - No raw content (reduces payload size)

2. BEST QUALITY (2 credits):
   Config: 9_optimal_quality
   - Advanced search depth (better relevance)
   - Advanced answer (more detailed)
   - Chunked content (better snippets)
   - Still no raw content to minimize metadata

3. IF YOU NEED FULL CONTENT:
   Config: 7_advanced_full
   - Advanced search with full markdown content
   - Use only if AI needs to analyze full pages
   - Warning: Much larger response size

RECOMMENDED: Start with config 8_optimal_fast for testing.
Upgrade to 9_optimal_quality if you need better accuracy.
    """)


def test_single_query_multiple_configs():
    """Quick test with a single query across key configurations"""
    print("\n" + "="*80)
    print("QUICK COMPARISON TEST")
    print("="*80)
    
    query = "What are the main causes of climate change?"
    
    quick_configs = {
        "basic_no_answer": {
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": False
        },
        "basic_with_answer": {
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True
        },
        "advanced_with_answer": {
            "search_depth": "advanced",
            "max_results": 3,
            "include_answer": "advanced",
            "chunks_per_source": 2
        }
    }
    
    results = {}
    for config_name, config in quick_configs.items():
        result = test_configuration(config_name, config, query)
        results[config_name] = result
        time.sleep(1)
    
    return results


if __name__ == "__main__":
    print("""
    ╔════════════════════════════════════════════════════════════════════╗
    ║           TAVILY SEARCH API CONFIGURATION TESTER                   ║
    ║                                                                    ║
    ║  This script tests different configurations to find the optimal   ║
    ║  setup for AI agents with question-based queries.                 ║
    ╚════════════════════════════════════════════════════════════════════╝
    """)
    
    print("\nSelect test mode:")
    print("1. Comprehensive test (all configurations)")
    print("2. Quick comparison (3 key configurations)")
    print("3. Custom single test")
    
    choice = input("\nEnter choice (1-3): ").strip()
    
    if choice == "1":
        run_comprehensive_tests()
    elif choice == "2":
        test_single_query_multiple_configs()
    elif choice == "3":
        query = input("Enter your query: ").strip()
        config = {
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,
            "include_raw_content": False
        }
        print("\nUsing default config for testing:")
        print(json.dumps(config, indent=2))
        test_configuration("custom_test", config, query)
    else:
        print("Invalid choice. Running comprehensive tests...")
        run_comprehensive_tests()
