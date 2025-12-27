# Tavily Search API - Quick Reference for AI Agents

## 🎯 TL;DR - Best Configuration

For question-based AI agent queries, use this:

```python
{
    "query": "your question here",
    "search_depth": "basic",          # 1 credit (use "advanced" for 2 credits)
    "max_results": 3,                 # 3-5 is optimal
    "include_answer": true,           # Get direct answer
    "include_raw_content": false      # No metadata overhead
}
```

**Cost:** 1 credit per request  
**Response time:** ~1-2 seconds  
**Perfect for:** 90% of question-based queries

---

## 📊 Configuration Options Explained

### `search_depth`

| Value | Cost | Speed | Use Case |
|-------|------|-------|----------|
| `"basic"` | 1 credit | Fast (~1-2s) | General questions, high volume |
| `"advanced"` | 2 credits | Slower (~2-3s) | Complex queries, better accuracy |

**Recommendation:** Start with `"basic"`, upgrade to `"advanced"` only when needed.

---

### `include_answer`

| Value | What You Get |
|-------|--------------|
| `false` | No answer, only search results |
| `true` | Quick LLM-generated answer |
| `"basic"` | Same as `true` |
| `"advanced"` | Detailed, comprehensive answer |

**Recommendation:** Always set to `true` or `"advanced"` for AI agents.

---

### `max_results`

| Value | Trade-off |
|-------|-----------|
| `1-3` | Fast, focused results |
| `5` | Good balance |
| `10+` | Slower, more noise, same credit cost |

**Recommendation:** Use `3` for most cases, `5` if you need more context.

---

### `include_raw_content`

| Value | Response Size | Use Case |
|-------|---------------|----------|
| `false` | ~5-10KB | ✅ Recommended for AI agents |
| `true` or `"markdown"` | ~100-500KB | Only if you need full page content |
| `"text"` | ~80-400KB | Plain text version of pages |

**Recommendation:** Keep as `false` unless you specifically need full content.

---

### `chunks_per_source` (Advanced only)

| Value | What You Get |
|-------|--------------|
| `1` | One 500-char snippet per source |
| `2` | Two snippets per source |
| `3` | Three snippets per source (max) |

**Recommendation:** Use `2` for balanced coverage.

---

## 💰 Cost Breakdown

### Basic Search (1 credit)
```json
{
    "search_depth": "basic",
    "include_answer": true
}
```
- **Free tier:** 1,000 requests/month
- **Paid:** $0.008 per request

### Advanced Search (2 credits)
```json
{
    "search_depth": "advanced",
    "include_answer": "advanced",
    "chunks_per_source": 2
}
```
- **Free tier:** 500 requests/month
- **Paid:** $0.016 per request

---

## 📈 Response Structure

### What You'll Get Back (with recommended config)

```json
{
  "query": "What is machine learning?",
  "answer": "Machine learning is a subset of AI that enables...",
  "results": [
    {
      "title": "Machine Learning - Wikipedia",
      "url": "https://en.wikipedia.org/wiki/Machine_learning",
      "content": "Machine learning is the study of...",
      "score": 0.95
    }
  ],
  "response_time": 1.67
}
```

### Key Fields for AI Agents

1. **`answer`** - Direct answer to the query (your primary response)
2. **`results[].content`** - Relevant snippets for context
3. **`results[].url`** - Citations/sources
4. **`results[].score`** - Relevancy score (0.0-1.0)

---

## 🚀 Quick Start Examples

### Python
```python
import requests

def tavily_search(query):
    response = requests.post(
        "https://api.tavily.com/search",
        headers={
            "Authorization": "Bearer YOUR_API_KEY",
            "Content-Type": "application/json"
        },
        json={
            "query": query,
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,
            "include_raw_content": False
        }
    )
    return response.json()

result = tavily_search("What is quantum computing?")
print(result["answer"])  # Use the direct answer
```

### cURL
```bash
curl -X POST https://api.tavily.com/search \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is quantum computing?",
    "search_depth": "basic",
    "max_results": 3,
    "include_answer": true,
    "include_raw_content": false
  }'
```

---

## ✅ Do's and ❌ Don'ts

### ✅ DO:
- Use `include_answer: true` for direct responses
- Keep `max_results` between 3-5
- Set `include_raw_content: false` (default)
- Cache results for repeated queries
- Use `basic` search for most queries
- Monitor credit usage

### ❌ DON'T:
- Request `raw_content` unless you need full pages
- Use high `max_results` (10+) unnecessarily
- Forget to include answers for AI agents
- Use `advanced` search for simple queries
- Make duplicate API calls without caching

---

## 🎓 When to Use Advanced Search

Upgrade from `basic` to `advanced` when:

- ✅ Query is complex or ambiguous
- ✅ High accuracy is critical
- ✅ Basic results aren't satisfactory
- ✅ You need better content snippets
- ✅ Budget allows 2x credit cost

Stay with `basic` when:

- ✅ Query is straightforward
- ✅ Speed matters
- ✅ High volume of requests
- ✅ Budget is constrained
- ✅ Basic results are good enough

---

## 📱 Testing Your Configuration

### Quick Test Script
```python
import requests
import json

API_KEY = "your-api-key-here"

configs = {
    "basic": {
        "query": "What causes earthquakes?",
        "search_depth": "basic",
        "max_results": 3,
        "include_answer": True,
        "include_raw_content": False
    },
    "advanced": {
        "query": "What causes earthquakes?",
        "search_depth": "advanced",
        "max_results": 3,
        "include_answer": "advanced",
        "include_raw_content": False,
        "chunks_per_source": 2
    }
}

for name, config in configs.items():
    response = requests.post(
        "https://api.tavily.com/search",
        headers={"Authorization": f"Bearer {API_KEY}"},
        json=config
    )
    data = response.json()
    print(f"\n{name.upper()} SEARCH:")
    print(f"Answer: {data['answer'][:100]}...")
    print(f"Time: {data['response_time']}s")
```

---

## 🔍 Common Patterns

### Pattern 1: Simple Q&A
```json
{
    "query": "Who invented the telephone?",
    "search_depth": "basic",
    "max_results": 3,
    "include_answer": true,
    "include_raw_content": false
}
```
**Use for:** Facts, definitions, simple questions

---

### Pattern 2: Complex Analysis
```json
{
    "query": "How does climate change affect ocean ecosystems?",
    "search_depth": "advanced",
    "max_results": 5,
    "include_answer": "advanced",
    "include_raw_content": false,
    "chunks_per_source": 3
}
```
**Use for:** Complex topics, detailed analysis, research

---

### Pattern 3: Recent Information
```json
{
    "query": "Latest developments in AI",
    "search_depth": "basic",
    "max_results": 5,
    "include_answer": true,
    "include_raw_content": false,
    "time_range": "week",
    "topic": "general"
}
```
**Use for:** Current events, recent news

---

## 📞 Support & Resources

- **API Key:** https://app.tavily.com
- **Documentation:** https://docs.tavily.com
- **Playground:** https://app.tavily.com/playground
- **Support:** support@tavily.com

---

## 🎯 Final Recommendation

For AI agents with question-based queries:

**90% of queries:** Use basic search with answer
**10% of queries:** Use advanced search for complex topics
**0% of queries:** Include raw_content (unless specifically needed)

This gives you the best balance of speed, cost, and relevance! 🚀
