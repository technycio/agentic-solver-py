#!/bin/bash

# Tavily Search API Testing with cURL
# Quick testing script for different configurations

API_KEY="<your-Tavily-api-key-here>"
BASE_URL="https://api.tavily.com"

echo "════════════════════════════════════════════════════════════════"
echo "    TAVILY SEARCH API - CURL TESTING SCRIPT"
echo "════════════════════════════════════════════════════════════════"
echo ""

# Test 1: Basic search with no answer (minimal metadata)
echo "TEST 1: Basic Search - Minimal (1 credit)"
echo "────────────────────────────────────────────────────────────────"
curl -s -X POST "${BASE_URL}/search" \
  -H "Authorization: Bearer ${API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the capital of France?",
    "search_depth": "basic",
    "max_results": 3,
    "include_answer": false,
    "include_raw_content": false
  }' | jq '.'

echo -e "\n\n"
sleep 2

# Test 2: Basic search WITH answer (recommended for AI agents)
echo "TEST 2: Basic Search with Answer (1 credit) - RECOMMENDED"
echo "────────────────────────────────────────────────────────────────"
curl -s -X POST "${BASE_URL}/search" \
  -H "Authorization: Bearer ${API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the capital of France?",
    "search_depth": "basic",
    "max_results": 3,
    "include_answer": true,
    "include_raw_content": false
  }' | jq '{
    query: .query,
    answer: .answer,
    response_time: .response_time,
    results_count: (.results | length),
    top_result: .results[0] | {title, url, content: (.content[:200] + "..."), score}
  }'

echo -e "\n\n"
sleep 2

# Test 3: Advanced search with detailed answer (2 credits)
echo "TEST 3: Advanced Search with Detailed Answer (2 credits)"
echo "────────────────────────────────────────────────────────────────"
curl -s -X POST "${BASE_URL}/search" \
  -H "Authorization: Bearer ${API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the capital of France?",
    "search_depth": "advanced",
    "max_results": 3,
    "include_answer": "advanced",
    "include_raw_content": false,
    "chunks_per_source": 2
  }' | jq '{
    query: .query,
    answer: .answer,
    response_time: .response_time,
    results_count: (.results | length),
    top_results: .results[0:2] | map({title, url, score, content_length: (.content | length)})
  }'

echo -e "\n\n"
sleep 2

# Test 4: Basic search with full content (for deep analysis)
echo "TEST 4: Basic Search with Raw Content - Full Markdown (1 credit)"
echo "────────────────────────────────────────────────────────────────"
curl -s -X POST "${BASE_URL}/search" \
  -H "Authorization: Bearer ${API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the capital of France?",
    "search_depth": "basic",
    "max_results": 2,
    "include_answer": true,
    "include_raw_content": "markdown"
  }' | jq '{
    query: .query,
    answer: .answer,
    response_time: .response_time,
    results_count: (.results | length),
    first_result_raw_content_length: (.results[0].raw_content | length),
    first_result_preview: (.results[0].raw_content[:300] + "...")
  }'

echo -e "\n\n"

# Test 5: Advanced with chunked content (best quality for AI)
echo "TEST 5: Advanced Search with Chunks - BEST QUALITY (2 credits)"
echo "────────────────────────────────────────────────────────────────"
curl -s -X POST "${BASE_URL}/search" \
  -H "Authorization: Bearer ${API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How does photosynthesis work?",
    "search_depth": "advanced",
    "max_results": 3,
    "include_answer": "advanced",
    "include_raw_content": false,
    "chunks_per_source": 3
  }' | jq '{
    query: .query,
    answer: .answer,
    response_time: .response_time,
    results: .results | map({
      title,
      score,
      content_chunks: .content
    })
  }'

echo -e "\n\n"
echo "════════════════════════════════════════════════════════════════"
echo "    TESTING COMPLETE"
echo "════════════════════════════════════════════════════════════════"
echo ""
echo "RECOMMENDATIONS:"
echo "  • For fastest/cheapest: Use Test 2 configuration (basic + answer)"
echo "  • For best quality: Use Test 5 configuration (advanced + chunks)"
echo "  • Only use raw_content if you need full page content"
echo ""
