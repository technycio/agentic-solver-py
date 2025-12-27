"""
Interactive Tavily Search Tester
Allows you to enter a custom query and test all search configurations
"""

import requests
import json
import time
from datetime import datetime

API_KEY = "<your-Tavily-api-key-here>"
BASE_URL = "https://api.tavily.com/search"

def make_request(config: dict) -> dict:
    """Make a Tavily Search request"""
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    try:
        start_time = time.time()
        response = requests.post(BASE_URL, headers=headers, json=config, timeout=30)
        elapsed_time = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            return {
                "success": True,
                "data": data,
                "elapsed_time": elapsed_time,
                "response_size": len(response.text)
            }
        else:
            return {
                "success": False,
                "error": f"HTTP {response.status_code}: {response.text}"
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

def print_separator(char="=", length=80):
    """Print a separator line"""
    print(char * length)

def print_result(config_name: str, config: dict, result: dict):
    """Print formatted results for a configuration"""
    print_separator("─")
    print(f"CONFIG: {config_name}")
    print_separator("─")
    
    # Print config details
    print(f"\n⚙️  Configuration:")
    print(f"   • Search Depth: {config.get('search_depth', 'N/A')}")
    print(f"   • Max Results: {config.get('max_results', 'N/A')}")
    print(f"   • Include Answer: {config.get('include_answer', 'N/A')}")
    print(f"   • Include Raw Content: {config.get('include_raw_content', 'N/A')}")
    if 'chunks_per_source' in config:
        print(f"   • Chunks Per Source: {config['chunks_per_source']}")
    
    # Estimate credits
    if config.get('search_depth') == 'advanced':
        credits = 2
    else:
        credits = 1
    print(f"   • Credits Used: {credits}")
    
    # Print raw request code
    print(f"\n📤 RAW REQUEST CODE:")
    print("─" * 80)
    
    # Generate the actual Python code
    config_str = json.dumps(config, indent=4)
    code = f'''
import requests

API_KEY = "<your-Tavily-api-key-here>"
BASE_URL = "https://api.tavily.com/search"

headers = {{
    "Authorization": f"Bearer {{API_KEY}}",
    "Content-Type": "application/json"
}}

config = {config_str}

response = requests.post(BASE_URL, headers=headers, json=config, timeout=30)

if response.status_code == 200:
    data = response.json()
    print(data)
else:
    print(f"Error: {{response.status_code}} - {{response.text}}")
'''
    
    for line in code.split('\n'):
        print(f"   {line}")
    print("─" * 80)
    
    if not result["success"]:
        print(f"\n❌ ERROR: {result['error']}")
        return
    
    data = result["data"]
    
    # Print timing and size info
    print(f"\n⏱️  Performance:")
    print(f"   • API Response Time: {data.get('response_time', 'N/A')}s")
    print(f"   • Total Elapsed Time: {result['elapsed_time']:.2f}s")
    print(f"   • Response Size: {result['response_size']:,} bytes ({result['response_size']/1024:.1f} KB)")
    
    # Print answer if present
    if "answer" in data and data["answer"]:
        answer = data["answer"]
        print(f"\n📝 ANSWER ({len(answer)} characters):")
        print(f"   {answer}")
    else:
        print(f"\n📝 ANSWER: Not included in this configuration")
    
    # Print results summary
    results = data.get("results", [])
    print(f"\n📚 SEARCH RESULTS ({len(results)} sources):")
    
    for i, result_item in enumerate(results, 1):
        print(f"\n   {i}. {result_item.get('title', 'N/A')[:70]}")
        print(f"      URL: {result_item.get('url', 'N/A')}")
        print(f"      Score: {result_item.get('score', 'N/A'):.4f}")
        
        content = result_item.get('content', '')
        if content:
            # Show content preview
            preview = content[:150].replace('\n', ' ')
            print(f"      Content: {preview}{'...' if len(content) > 150 else ''}")
        
        if 'raw_content' in result_item and result_item.get('raw_content'):
            raw_len = len(result_item.get('raw_content', ''))
            print(f"      ⚠️  Raw Content Included: {raw_len:,} characters")
    
    print()

def test_all_configs(query: str):
    """Test all configurations with the given query"""
    
    configs = {
        "1. Basic - No Answer (1 credit)": {
            "query": query,
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": False,
            "include_raw_content": False
        },
        "2. Basic + Answer (1 credit) ⭐ RECOMMENDED": {
            "query": query,
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,
            "include_raw_content": False
        },
        "3. Basic + Answer + 5 Results (1 credit)": {
            "query": query,
            "search_depth": "basic",
            "max_results": 5,
            "include_answer": True,
            "include_raw_content": False
        },
        "4. Advanced + Answer + Chunks (2 credits) ⭐ BEST QUALITY": {
            "query": query,
            "search_depth": "advanced",
            "max_results": 3,
            "include_answer": "advanced",
            "include_raw_content": False,
            "chunks_per_source": 2
        },
        "5. Advanced + Detailed Answer + Max Chunks (2 credits)": {
            "query": query,
            "search_depth": "advanced",
            "max_results": 5,
            "include_answer": "advanced",
            "include_raw_content": False,
            "chunks_per_source": 3
        },
        "6. Basic + Raw Content (1 credit) ⚠️ LARGE": {
            "query": query,
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,
            "include_raw_content": "markdown"
        },
        "7. Advanced + Raw Content (2 credits) ⚠️ VERY LARGE": {
            "query": query,
            "search_depth": "advanced",
            "max_results": 3,
            "include_answer": "advanced",
            "include_raw_content": "markdown",
            "chunks_per_source": 3
        }
    }
    
    print_separator()
    print(f"TESTING QUERY: '{query}'")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print_separator()
    print()
    
    results = {}
    total_credits = 0
    
    for i, (config_name, config) in enumerate(configs.items(), 1):
        print(f"\n\n{'='*80}")
        print(f"TEST {i}/{len(configs)}")
        print_result(config_name, config, make_request(config))
        
        # Calculate credits
        if config.get('search_depth') == 'advanced':
            total_credits += 2
        else:
            total_credits += 1
        
        # Rate limiting - wait between requests
        if i < len(configs):
            time.sleep(1)
    
    # Print final summary
    print("\n\n" + "="*80)
    print("SUMMARY & COMPARISON")
    print("="*80)
    
    print(f"\n📊 Total Tests Run: {len(configs)}")
    print(f"💰 Total Credits Used: {total_credits}")
    print(f"🔍 Query Tested: '{query}'")
    
    print("\n\n" + "="*80)
    print("RECOMMENDATIONS FOR YOUR QUERY")
    print("="*80)
    print("""
Based on the results above, here's what to consider:

✅ FOR MOST QUERIES:
   Use Config #2 (Basic + Answer)
   • Fast response (1-2 seconds)
   • Direct answer included
   • Relevant snippets
   • Only 1 credit per request

⭐ FOR COMPLEX/IMPORTANT QUERIES:
   Use Config #4 (Advanced + Answer + Chunks)
   • Better relevancy and accuracy
   • More detailed answer
   • Chunked content for better context
   • 2 credits per request

❌ AVOID UNLESS NECESSARY:
   Configs #6 and #7 (with raw_content)
   • Much larger responses (10-50x size)
   • Slower processing
   • Only use if you need full page content
   
💡 TIP: Compare the 'Answer' sections above to see quality differences!
    """)
    
    # Offer to save results
    try:
        save_choice = input("\nWould you like to save these results to a file? (y/n): ").strip().lower()
        if save_choice == 'y':
            filename = f"tavily_interactive_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            # Note: In a real implementation, you'd save the actual results here
            print(f"✅ Results would be saved to: {filename}")
    except (EOFError, KeyboardInterrupt):
        print("\n")

def main():
    """Main interactive loop"""
    print("""
╔═══════════════════════════════════════════════════════════════════════╗
║            TAVILY SEARCH - INTERACTIVE QUERY TESTER                   ║
║                                                                       ║
║  Test your own queries with all different Tavily configurations      ║
║  and see how the results differ!                                     ║
╚═══════════════════════════════════════════════════════════════════════╝
    """)
    
    try:
        while True:
            print("\n" + "="*80)
            print("ENTER YOUR QUERY")
            print("="*80)
            print("\nExample queries:")
            print("  • What are the benefits of meditation?")
            print("  • How does blockchain technology work?")
            print("  • What causes climate change?")
            print("  • Who won the Nobel Prize in Physics in 2023?")
            print("\nType 'quit' or 'exit' to stop")
            print()
            
            try:
                query = input("Enter your query: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n\n👋 Thanks for using Tavily Interactive Tester!")
                break
            
            if query.lower() in ['quit', 'exit', 'q']:
                print("\n👋 Thanks for using Tavily Interactive Tester!")
                break
            
            if not query:
                print("❌ Please enter a valid query")
                continue
            
            # Confirm before running all tests (uses credits)
            print(f"\n⚠️  This will run 7 different configurations on your query.")
            print(f"💰 Total cost: 10 API credits")
            print(f"    (1+1+1+2+2+1+2 = 10 credits)")
            
            try:
                confirm = input("\nProceed with tests? (y/n): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\n\n👋 Thanks for using Tavily Interactive Tester!")
                break
            
            if confirm != 'y':
                print("❌ Tests cancelled")
                continue
            
            # Run all tests
            test_all_configs(query)
            
            # Ask if user wants to test another query
            try:
                another = input("\n\nTest another query? (y/n): ").strip().lower()
                if another != 'y':
                    print("\n👋 Thanks for using Tavily Interactive Tester!")
                    break
            except (EOFError, KeyboardInterrupt):
                print("\n\n👋 Thanks for using Tavily Interactive Tester!")
                break
    
    except KeyboardInterrupt:
        print("\n\n👋 Thanks for using Tavily Interactive Tester!")

if __name__ == "__main__":
    main()
