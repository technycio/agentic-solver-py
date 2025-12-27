# Tavily Search API Testing

This directory contains testing scripts to find the optimal Tavily Search configuration for AI agents with question-based queries.

## 🎯 Goal

Find the best Tavily Search configuration that provides:
- **Relevant search information** without excessive metadata
- **Direct answers** to questions
- **Minimal response overhead** for faster processing
- **Cost-effective** API usage

## 📁 Files

- **`interactive_test.py`** - 🌟 Interactive tool to test YOUR queries (START HERE!)
- **`simple_test.py`** - Quick test with optimal configurations
- **`test_tavily_search.py`** - Comprehensive testing suite comparing 9 different configurations
- **`compare_configs.py`** - Side-by-side comparison of different configurations
- **`test_tavily_curl.sh`** - Shell script for testing with curl commands
- **`requirements.txt`** - Python dependencies
- **`QUICK_REFERENCE.md`** - Quick reference guide for all configuration options

## 🚀 Quick Start

### Option 1: Interactive Testing (🌟 BEST - Test Your Own Queries!)

```bash
# Install dependencies
pip install -r requirements.txt

# Run the interactive tester
python interactive_test.py
```

This lets you:
- ✅ Enter your own custom queries
- ✅ See all 7 configurations side-by-side
- ✅ Compare answer quality and response size
- ✅ Understand credit costs for each config
- ✅ Get personalized recommendations

**Perfect for:** Testing your specific use case before integrating!

### Option 2: Simple Python Test

```bash
# Run the simple test
python simple_test.py
```

This will test both basic and advanced search configurations with example queries.

### Option 3: Comprehensive Testing

```bash
# Run comprehensive tests (all 9 configurations)
python test_tavily_search.py
```

Choose from:
1. Comprehensive test (all configurations)
2. Quick comparison (3 key configurations)
3. Custom single test

Results are saved to a timestamped JSON file.

### Option 4: Side-by-Side Comparison

```bash
# Compare configurations with response size analysis
python compare_configs.py
```

Shows detailed comparison including:
- Response sizes (KB)
- Answer quality differences
- Raw content impact
- Credit costs

### Option 5: cURL Testing

```bash
# Make script executable
chmod +x test_tavily_curl.sh

# Run curl tests
./test_tavily_curl.sh
```

## 🎯 Recommended Configurations

### For Most AI Agents (1 credit per request)

**BASIC SEARCH WITH ANSWER** - Best balance of speed, cost, and relevance:

```json
{
  "query": "your question here",
  "search_depth": "basic",
  "max_results": 3,
  "include_answer": true,
  "include_raw_content": false
}
```

**Why this works:**
- ✅ Returns a direct LLM-generated answer
- ✅ Provides 3 relevant sources with content snippets
- ✅ Fast response times (typically < 2 seconds)
- ✅ No unnecessary metadata
- ✅ Only 1 API credit per request
- ✅ Optimal for high-volume agent usage

### For High-Quality Results (2 credits per request)

**ADVANCED SEARCH WITH DETAILED ANSWER** - When accuracy is critical:

```json
{
  "query": "your question here",
  "search_depth": "advanced",
  "max_results": 3,
  "include_answer": "advanced",
  "include_raw_content": false,
  "chunks_per_source": 2
}
```

**Why this works:**
- ✅ More relevant search results (better AI ranking)
- ✅ Detailed, comprehensive answers
- ✅ Chunked content provides better snippets (max 500 chars each)
- ✅ Still no metadata overhead
- ⚠️ Costs 2 API credits per request

## 📊 Configuration Comparison

| Config | Search Depth | Answer | Credits | Use Case |
|--------|-------------|---------|---------|----------|
| **Basic + Answer** | basic | true | 1 | General questions, high volume |
| **Advanced + Answer** | advanced | advanced | 2 | Complex queries, accuracy critical |
| **Basic + Content** | basic | true | 1 | Need full page content |
| **Advanced + Chunks** | advanced | advanced | 2 | Best quality + snippets |

## 🔍 What You Get Back

### Basic Search Response (1 credit):
```json
{
  "query": "What is machine learning?",
  "answer": "Machine learning is a subset of artificial intelligence...",
  "results": [
    {
      "title": "Machine Learning - Wikipedia",
      "url": "https://...",
      "content": "Machine learning (ML) is a field of study...",
      "score": 0.95
    }
  ],
  "response_time": 1.67
}
```

### Advanced Search Response (2 credits):
```json
{
  "query": "What is machine learning?",
  "answer": "Machine learning is a comprehensive field...[more detailed]",
  "results": [
    {
      "title": "Machine Learning - Wikipedia",
      "url": "https://...",
      "content": "<chunk 1> Machine learning fundamentals... [...] <chunk 2> Applications include...",
      "score": 0.98
    }
  ],
  "response_time": 2.15
}
```

## ❌ What to Avoid

### DON'T use `include_raw_content: true` unless necessary

This adds the full HTML/markdown of each page, which:
- 📈 Increases response size dramatically
- ⏱️ Increases latency
- 💰 Wastes tokens if you don't need full content
- 🧠 Most AI agents only need the answer + snippets

**Only use if:**
- You need to analyze full page content
- You're doing deep content extraction
- You need specific details not in snippets

### DON'T request too many results

```json
// ❌ BAD - Wastes credits and adds noise
{
  "max_results": 20
}

// ✅ GOOD - 3-5 results is optimal
{
  "max_results": 3
}
```

More results = more processing time and often lower-quality results at the end.

## 💡 Usage Tips

### 1. Start with Basic Search
```python
# For 90% of questions, basic search is sufficient
config = {
    "search_depth": "basic",
    "max_results": 3,
    "include_answer": true,
    "include_raw_content": false
}
```

### 2. Upgrade to Advanced When Needed
```python
# For complex or ambiguous queries
if is_complex_query(query):
    config["search_depth"] = "advanced"
    config["include_answer"] = "advanced"
    config["chunks_per_source"] = 2
```

### 3. Use the Answer Field
The `answer` field is an LLM-generated response - perfect for AI agents:
```python
response = tavily_search(query)
# Use response["answer"] as your primary information source
# Use response["results"] for citations and additional context
```

### 4. Monitor Credits
- Basic search: 1 credit
- Advanced search: 2 credits
- Free tier: 1,000 credits/month
- Plan accordingly based on expected query volume

## 🧪 Test Different Queries

Try the comprehensive test with your own queries:

```python
# Edit TEST_QUERIES in test_tavily_search.py
TEST_QUERIES = [
    "Your question 1?",
    "Your question 2?",
    "Your question 3?"
]
```

## 📈 Monitoring Response Quality

Track these metrics:
- **Response time** - How fast you get results
- **Answer quality** - Is the answer accurate and complete?
- **Source relevance** - Are the results relevant to the query?
- **Score values** - Higher scores = more relevant (0.0 - 1.0)

## 🔗 API Documentation

Full Tavily API docs: https://docs.tavily.com/

Key endpoints:
- `/search` - Main search endpoint (what we're testing)
- `/extract` - Extract content from specific URLs
- `/crawl` - Crawl websites (Beta)
- `/map` - Generate site maps (Beta)

## 🎓 Best Practices

1. **Cache results** - Don't search the same query repeatedly
2. **Batch queries** - Group similar searches when possible
3. **Start basic** - Upgrade to advanced only when needed
4. **Monitor costs** - Track credit usage with `/usage` endpoint
5. **Handle errors** - Implement retry logic with exponential backoff

## 🤝 Support

- API Key: Get yours at https://app.tavily.com
- Documentation: https://docs.tavily.com
- Support: support@tavily.com

## 📝 Summary

**For question-based AI agent queries, use:**

```json
{
  "search_depth": "basic",
  "max_results": 3,
  "include_answer": true,
  "include_raw_content": false
}
```

This gives you:
- ✅ Direct answers to questions
- ✅ Relevant content snippets
- ✅ Fast responses
- ✅ Minimal overhead
- ✅ Cost-effective (1 credit)

Upgrade to `"advanced"` only for complex queries requiring higher accuracy.
