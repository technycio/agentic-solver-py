"""
Agent module for the agentic-py backend.

This module handles interaction with language models and web search
integration for autonomous agent functionality.
"""

import os
import json
import time
import random
import re
import requests
import uuid
from datetime import datetime
from collections import deque
from typing import List, Dict, Tuple, Any, Optional, Union
from dotenv import load_dotenv

from memory import retrieve_from_memory, add_to_memory
from utils import (
    log_with_prefix,
    safe_json_loads,
    normalize_string_for_comparison,
    calculate_retry_delay
)
from tavily_utils import web_brief
from logging_config import get_logger
import ascii_art
from constants import (
    SEARCH_HISTORY_MAX_SIZE,
    QUERY_HISTORY_MAX_SIZE,
    SUFFIX_HISTORY_MAX_SIZE,
    DEFAULT_NUM_CTX,
    DEFAULT_NUM_KEEP,
    DEFAULT_RECENT_DOCS_N,
    DEFAULT_SEARCH_FLOOR,
    DEFAULT_SEARCH_WINDOW,
    MAX_SEARCH_RATE,
    DEFAULT_OLLAMA_HTTP_TIMEOUT,
    DEFAULT_OLLAMA_RETRIES,
    MAX_COMPLETION_TOKENS,
    TRANSIENT_HTTP_STATUS_CODES,
    DEFAULT_TEMPERATURE,
    DEFAULT_TOP_P,
    DEFAULT_REPETITION_PENALTY,
    SUFFIX_VARIANTS,
    DEFAULT_SYSTEM_BRIEF,
    SEARCH_DECIDER_PROMPT,
    SYSTEM_MESSAGE_CONTENT,
    MEMORY_SAMPLE_SIZE
)


class GenericQueryEvolution:
    def __init__(self):
        self.query_performance = {}
        self.evolution_patterns = {
            "broad_to_specific": self._broad_to_specific,
            "temporal_evolution": self._temporal_evolution,
            "aspect_evolution": self._aspect_evolution,
            "depth_evolution": self._depth_evolution
        }
    
    def evolve_query(self, current_query: str, previous_queries: list, results_context: dict | None = None) -> str:
        """Generic query evolution that works for any domain"""
        
        # Pattern 1: If previous results were poor, get more specific
        if results_context and results_context.get("useful_count", 0) < 2:
            evolved = self.evolution_patterns["broad_to_specific"](current_query)
            # Avoid getting stuck - if already tried specificity, try aspect
            if any("specific" in q.lower() or "detailed" in q.lower() for q in previous_queries[-2:]):
                return self.evolution_patterns["aspect_evolution"](current_query, previous_queries)
            return evolved
        
        # Pattern 2: Temporal evolution for time-sensitive topics
        if self._is_time_sensitive(current_query, previous_queries):
            return self.evolution_patterns["temporal_evolution"](current_query)
        
        # Pattern 3: Aspect evolution - explore different angles (prioritize this for diversity)
        if len(previous_queries) > 0:
            return self.evolution_patterns["aspect_evolution"](current_query, previous_queries)
        
        # Pattern 4: Default - increase depth/comprehensiveness
        return self.evolution_patterns["depth_evolution"](current_query)
    
    def _broad_to_specific(self, query: str) -> str:
        """Make query more specific without domain assumptions"""
        # Remove common generic terms that might make query too broad
        generic_terms = ["about", "information", "details", "overview", "basics"]
        words = [word for word in query.split() if word.lower() not in generic_terms]
        base_query = " ".join(words)
        
        # Add specificity modifiers
        specificity_modifiers = [
            "specific", "detailed", "comprehensive", "in-depth", 
            "advanced", "technical", "practical"
        ]
        
        # Choose a modifier that adds new information
        for modifier in specificity_modifiers:
            if modifier not in query.lower():
                return f"{base_query} {modifier}"
        
        return f"{base_query} specific details"
    
    def _temporal_evolution(self, query: str) -> str:
        """Add temporal context without assuming topic"""
        time_modifiers = [
            "latest", "recent", "current", "emerging", "new",
            "2024", "2025", "recent developments", "current trends"
        ]
        
        # Remove any existing time modifiers
        base_query = query
        for modifier in time_modifiers:
            base_query = base_query.replace(modifier, "").strip()
        
        # Add a new time modifier
        for modifier in time_modifiers:
            if modifier not in query.lower():
                return f"{base_query} {modifier}"
        
        return f"{base_query} latest"
    
    def _aspect_evolution(self, query: str, previous_queries: list) -> str:
        """Explore different aspects of the topic"""
        # GENERIC aspect modifiers that work for any domain
        aspect_modifiers = [
            "specific examples",
            "detailed methods",
            "step-by-step guide",
            "expert recommendations",
            "common mistakes to avoid",
            "best practices",
            "recent innovations",
            "practical applications",
            "comparative analysis",
            "key considerations",
            "latest research",
            "user experiences"
        ]
        
        # Check which aspects haven't been explored
        explored_aspects = []
        for past_query in previous_queries:
            query_lower = past_query.lower()
            for aspect in aspect_modifiers:
                # Check for key terms from the aspect
                key_terms = aspect.split()[:2]  # First 2 words
                if all(term in query_lower for term in key_terms):
                    explored_aspects.append(aspect)
        
        # Try a new aspect that hasn't been explored
        for aspect in aspect_modifiers:
            if aspect not in explored_aspects:
                # Extract base topic from query
                base_topic = query.split(" - ")[0] if " - " in query else query
                return f"{base_topic} - {aspect}"
        
        # All aspects explored - add temporal specificity
        return f"{query} - latest 2025"
    
    def _depth_evolution(self, query: str) -> str:
        """Increase depth without domain knowledge"""
        depth_indicators = [
            "comprehensive", "in-depth", "detailed", "thorough",
            "extensive", "complete", "advanced"
        ]
        
        # Add depth indicator if not present
        for indicator in depth_indicators:
            if indicator not in query.lower():
                return f"{query} {indicator}"
        
        return f"{query} comprehensive analysis"
    
    def _is_time_sensitive(self, query: str, previous_queries: list) -> bool:
        """Check if topic might benefit from temporal context"""
        time_indicators = ["trend", "development", "news", "update", "current", "recent"]
        return any(indicator in query.lower() for indicator in time_indicators)
    
    def _extract_entities(self, queries: list) -> set:
        """Extract key entities and topics from past queries."""
        entities = set()
        # Generic patterns - extract capitalized words and quoted terms
        for query in queries:
            # Extract capitalized words (likely proper nouns/entities)
            words = query.split()
            for word in words:
                if word and word[0].isupper() and len(word) > 2:
                    entities.add(word)
            
            # Extract quoted terms
            import re
            quoted = re.findall(r'"([^"]+)"', query)
            entities.update(quoted)
        
        return entities

# Load environment variables
load_dotenv()

logger = get_logger("agent")

# Initialize state tracking
_search_hist = deque(maxlen=SEARCH_HISTORY_MAX_SIZE)  # Track search decisions
_query_hist = deque(maxlen=QUERY_HISTORY_MAX_SIZE)    # Track web queries
_suffix_hist = deque(maxlen=SUFFIX_HISTORY_MAX_SIZE)  # Track query suffixes

# Generate session ID for this process (persists until restart)
# Format: timestamp_pid_random - allows filtering queries by session
_SESSION_ID = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{os.getpid()}_{uuid.uuid4().hex[:6]}"

# Initialize generic query evolver
_generic_evolver = GenericQueryEvolution()

# LLM Configuration from environment (Llama API)
OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY")  # Using OLLAMA prefix for backwards compatibility
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/chat")  # Llama API endpoint
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "Llama-4-Scout-17B-16E-Instruct-FP8")
OLLAMA_HTTP_TIMEOUT = int(os.getenv("OLLAMA_HTTP_TIMEOUT", str(DEFAULT_OLLAMA_HTTP_TIMEOUT)))
OLLAMA_RETRIES = int(os.getenv("OLLAMA_RETRIES", str(DEFAULT_OLLAMA_RETRIES)))

# Memory and generation configuration
VECTOR_DB_PATH = os.getenv("VECTOR_DB_PATH", "./vector_db.json")
RECENT_DOCS_N = int(os.getenv("RECENT_DOCS_N", str(DEFAULT_RECENT_DOCS_N)))
NUM_CTX = int(os.getenv("NUM_CTX", str(DEFAULT_NUM_CTX)))
NUM_KEEP = int(os.getenv("NUM_KEEP", str(DEFAULT_NUM_KEEP)))

# Search decision configuration
SEARCH_FLOOR = float(os.getenv("SEARCH_FLOOR", str(DEFAULT_SEARCH_FLOOR)))
SEARCH_WINDOW = int(os.getenv("SEARCH_WINDOW", str(DEFAULT_SEARCH_WINDOW)))

# Load system brief from environment or default
_raw_system_brief = os.getenv("SYSTEM_BRIEF")
if _raw_system_brief:
    # Convert literal \n into real newlines
    SYSTEM_BRIEF = _raw_system_brief.replace("\\n", "\n")
else:
    SYSTEM_BRIEF = DEFAULT_SYSTEM_BRIEF


def _pack_messages(prompt: str, context_text: str = "", web_context: str = "") -> List[Dict[str, str]]:
    """
    Pack messages for the language model.
    
    Args:
        prompt: The task prompt
        context_text: Optional context from memory (past tasks/results)
        web_context: Optional fresh web search results (current task)
        
    Returns:
        List of message dictionaries in the format expected by the LLM API
    """
    # Build context blocks with clear separation
    context_parts = []
    
    # Web search results should be PRIORITIZED (most recent, most relevant)
    if web_context and web_context.strip():
        context_parts.append(f"=== FRESH WEB SEARCH RESULTS (Use these as PRIMARY source) ===\n{web_context.strip()}")
    
    # Memory context is SECONDARY (historical reference only)
    if context_text and context_text.strip():
        context_parts.append(f"=== PAST KNOWLEDGE (For reference, do NOT repeat) ===\n{context_text.strip()}")
    
    context_block = "\n\n".join(context_parts)
    
    # Build task instruction
    task_block = f"{prompt.strip()}"
    if context_block:
        task_block += f"\n\n{context_block}"
    
    # Add explicit instruction to use fresh results
    instruction = ""
    if web_context:
        instruction = "\n\n**CRITICAL INSTRUCTION:**\n- Base your response PRIMARILY on the FRESH WEB SEARCH RESULTS above\n- Extract SPECIFIC details (names, dates, facts, data) from the search results\n- Do NOT generate generic responses - be specific and cite the search findings\n- Past knowledge is for context only - DO NOT simply repeat past analysis"

    return [
        {"role": "system", "content": SYSTEM_MESSAGE_CONTENT},
        {"role": "user", "content": f"{task_block}{instruction}\n\n[System Brief]\n{SYSTEM_BRIEF}"},
    ]

def _ask_ollama(messages: List[Dict[str, str]]) -> str:
    """
    Send a request to the Llama API and return the response.
    
    Args:
        messages: List of message dictionaries to send to the LLM
        
    Returns:
        The response text from the LLM
        
    Raises:
        RuntimeError: If the LLM request fails after all retries
    """
    start_time = time.time()
    log_with_prefix(f"Running.. payloads= {len(messages)}", "LLM_START")
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {OLLAMA_API_KEY}"
    }

    last_error = None
    for attempt in range(1, OLLAMA_RETRIES + 1):
        try:
            response = requests.post(
                OLLAMA_URL,
                headers=headers,
                json={
                    "model": OLLAMA_MODEL,
                    "messages": messages,
                    "stream": False,
                    "temperature": DEFAULT_TEMPERATURE,
                    "max_tokens": MAX_COMPLETION_TOKENS
                },
                timeout=OLLAMA_HTTP_TIMEOUT,
            )

            if response.status_code in TRANSIENT_HTTP_STATUS_CODES:
                last_error = RuntimeError(f"Llama {response.status_code}")
                log_with_prefix(f"transient {response.status_code}, attempt {attempt}/{OLLAMA_RETRIES}", "LLM")
                time.sleep(calculate_retry_delay(attempt))
                continue

            response.raise_for_status()
            data = response.json()

            duration = time.time() - start_time
            log_with_prefix(f"ok in {duration:.1f}s", "LLM")
            try:
                ascii_art.llm_processing(duration)
            except Exception:
                pass  # Don't let ASCII issues break LLM processing

            # Handle different API response formats
            if "completion_message" in data:
                content = data["completion_message"].get("content")
                if isinstance(content, dict) and "text" in content:
                    return content["text"]
                if isinstance(content, str):
                    return content

            if "choices" in data and data["choices"]:
                choice = data["choices"][0]
                if "message" in choice and "content" in choice["message"]:
                    return choice["message"]["content"]
                if "content" in choice:
                    return choice["content"]
            
            # Fallback if no content found
            logger.warning("Unexpected response format from LLM API")
            return ""

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            last_error = e
            log_with_prefix(f"network/timeout, attempt {attempt}/{OLLAMA_RETRIES}: {e}", "LLM")
            time.sleep(calculate_retry_delay(attempt))
        except Exception as e:
            last_error = e
            break

    logger.error(f"LLM API error: {last_error}")
    raise last_error if last_error else RuntimeError("Unknown LLM API error")

def _decide_search(prompt: str) -> Tuple[bool, str]:
    """
    Determine if a web search should be performed for the given task.
    
    Args:
        prompt: The task prompt
        
    Returns:
        Tuple of (should_search, search_query)
    """
    # Calculate prior probability based on search history
    prior = (sum(1 for x in _search_hist if x == "true") / len(_search_hist)) <= MAX_SEARCH_RATE if _search_hist else True
    
    # Sample from semantic memory for context using current task prompt
    # Retrieve relevant past results to inform search decisions
    task_pool = retrieve_from_memory(query=prompt, k=RECENT_DOCS_N * 2, vector_type="task_result")
    search_pool = retrieve_from_memory(query=prompt, k=RECENT_DOCS_N * 2, vector_type="search_result")
    
    # Also get recent results regardless of similarity (for diversity)
    recent_task_pool = retrieve_from_memory(query="", k=RECENT_DOCS_N, vector_type="task_result")
    
    # Combine pools, deduplicate by ID
    seen_ids = set()
    combined_pool = []
    for doc in task_pool + search_pool + recent_task_pool:
        doc_id = doc.get("id")
        if doc_id not in seen_ids:
            combined_pool.append(doc)
            seen_ids.add(doc_id)
    
    # Sample with increased size for better context
    sample_size = min(MEMORY_SAMPLE_SIZE * 2, len(combined_pool))
    if len(combined_pool) > sample_size:
        try:
            docs = random.sample(combined_pool, sample_size)
        except ValueError:
            docs = combined_pool[-sample_size:]
    else:
        docs = combined_pool
    
    # Provide structured context about past results with diversity analysis
    context_parts = []
    covered_topics = set()
    if docs:
        context_parts.append("Relevant past results:")
        for i, doc in enumerate(docs[:5]):  # Show top 5 for better context
            text = doc.get("text", "")
            text_preview = text[:200] + "..." if len(text) > 200 else text
            context_parts.append(f"{i+1}. {text_preview}")
            
            # Extract covered topics for gap analysis (generic keywords)
            text_lower = text.lower()
            if "example" in text_lower or "specific" in text_lower:
                covered_topics.add("examples")
            if "method" in text_lower or "technique" in text_lower or "how" in text_lower:
                covered_topics.add("methods")
            if "comparison" in text_lower or "versus" in text_lower or "vs" in text_lower:
                covered_topics.add("comparisons")
            if "case" in text_lower or "study" in text_lower or "real-world" in text_lower:
                covered_topics.add("case_studies")
            if "best practice" in text_lower or "recommendation" in text_lower:
                covered_topics.add("best_practices")
            if "impact" in text_lower or "effect" in text_lower or "result" in text_lower:
                covered_topics.add("impact")
        
        # Add gap analysis
        all_topics = {"examples", "methods", "comparisons", "case_studies", "best_practices", "impact"}
        gaps = all_topics - covered_topics
        if gaps:
            context_parts.append(f"\nKnowledge gaps: {', '.join(gaps)} not yet thoroughly covered")
    
    context = "\n".join(context_parts)
    
    # Retrieve past search queries from both sources:
    # 1. _query_hist: In-memory session queries (reset on process restart)
    # 2. memory: Persistent historical queries from Qdrant (survives sessions)
    # 
    # This design allows:
    # - Fresh sessions to start with clean _query_hist (no session lock-in)
    # - But still learn from historical patterns (institutional memory)
    # - Within-session diversity through _query_hist tracking
    # 
    # Get historical queries from OTHER sessions (exclude current session)
    # This prevents mixing current session exploration with historical patterns
    all_past_queries = retrieve_from_memory(query="search query", k=20, vector_type="search_query")
    current_session_count = sum(1 for q in all_past_queries if q.get("metadata", {}).get("session_id") == _SESSION_ID)
    past_queries_memory = [
        q for q in all_past_queries 
        if q.get("metadata", {}).get("session_id") != _SESSION_ID  # Filter out current session
    ][:8]  # Limit to 8 historical queries from other sessions
    
    if current_session_count > 0:
        log_with_prefix(
            f"Filtered {current_session_count} queries from current session (ID: {_SESSION_ID[:16]}...)", 
            "SESSION_FILTER"
        )
    
    # Build comprehensive search context
    search_context_parts = []
    
    # Add recent session queries (most recent, in-memory)
    # Note: Will be empty in fresh sessions - this is intentional!
    if _query_hist:
        search_context_parts.append("Recent session queries (most recent first):")
        for i, q in enumerate(list(_query_hist)[-5:]):  # Last 5 queries
            search_context_parts.append(f"  {i+1}. {q}")
    
    # Add historical queries from memory (diverse perspective)
    if past_queries_memory:
        search_context_parts.append("\nHistorical search patterns from memory:")
        seen_queries = set(_query_hist) if _query_hist else set()
        unique_count = 0
        for query_doc in past_queries_memory:
            # Try to get the actual query from metadata first
            metadata = query_doc.get("metadata", {})
            actual_query = metadata.get("query", "")
            
            # Fallback to extracting from text
            if not actual_query:
                query_text = query_doc.get("text", "")
                if "Search query:" in query_text:
                    actual_query = query_text.replace("Search query:", "").strip().split('\n')[0]
            
            # Only show unique queries
            if actual_query and actual_query not in seen_queries:
                search_context_parts.append(f"  - {actual_query[:120]}")
                seen_queries.add(actual_query)
                unique_count += 1
                if unique_count >= 5:  # Limit to 5 unique historical queries
                    break
    
    search_context = "\n".join(search_context_parts) if search_context_parts else ""
    
    # Add strategic evolution guidance based on system brief
    evolution_guidance = f"\nEvolution guidance: Consider evolving queries based on gaps in current knowledge and the research goals in the system brief. The system brief indicates: {SYSTEM_BRIEF[:200]}..."

    # Build explicit diversity instruction with similarity check
    diversity_instruction = ""
    if search_context:
        # Check if recent queries are too similar
        recent_queries_list = list(_query_hist)[-3:] if _query_hist else []
        if len(recent_queries_list) >= 2:
            # Simple similarity check - count common words
            from utils import normalize_string_for_comparison
            normalized_recent = [normalize_string_for_comparison(q) for q in recent_queries_list]
            
            # Check if queries are becoming repetitive
            if len(set(normalized_recent)) < len(normalized_recent):
                diversity_instruction = "\n\n**⚠️ WARNING: Recent queries are repetitive! Your new query MUST explore a COMPLETELY DIFFERENT angle.**\n"
        
        diversity_instruction += "\n**CRITICAL DIVERSITY REQUIREMENT:**\n"
        diversity_instruction += "- DO NOT repeat similar patterns from past queries\n"
        diversity_instruction += "- Focus on SPECIFIC details, names, or examples related to the topic\n"
        diversity_instruction += "- Target TEMPORAL specificity (2025, latest, recent, current)\n"
        diversity_instruction += "- Explore DIFFERENT aspects (if past covered methods, try examples or comparisons)\n"
        diversity_instruction += "- Use CONCRETE terms over generic phrases\n"
    
    # Construct messages for the decider with enhanced context
    messages = [
        {"role": "system", "content": SEARCH_DECIDER_PROMPT},
        {"role": "user", "content":
            f"Task: {prompt.strip()}\n\n"
            f"=== Past Coverage ===\n{context}\n\n"
            f"=== Past Search Queries ===\n{search_context}\n"
            f"{diversity_instruction}\n\n"
            f"=== Evolution Guidance ===\n{evolution_guidance}\n\n"
            f"=== Search Statistics ===\n"
            f"Prior rate: {prior}, Recent decisions: {list(_search_hist)[-3:] if _search_hist else []}\n\n"
            f"=== System Brief ===\n{SYSTEM_BRIEF[:300]}..."
        },
    ]

    # Get decision from LLM
    raw_response = _ask_ollama(messages).strip()
    log_with_prefix(f"Raw LLM response: {raw_response}", "DEBUG_DECIDE")
    
    try:
        # Extract and parse JSON response
        decision_json = safe_json_loads(raw_response)
        if decision_json:
            log_with_prefix(f"Parsed decision: {decision_json}", "DEBUG_DECIDE")
            do_search = bool(decision_json.get("do_search", False))
            query = decision_json.get("query", "")
            
            # Apply search rate floor if needed
            if not do_search:
                do_search = _apply_search_rate_floor()
                
            if do_search and query:
                # Transform the evolved search terms into a natural question
                natural_query = _transform_to_natural_question(query)
                
                # Validate diversity - check if too similar to recent queries
                if _query_hist:
                    from utils import normalize_string_for_comparison
                    normalized_new = normalize_string_for_comparison(natural_query)
                    normalized_recent = [normalize_string_for_comparison(q) for q in list(_query_hist)[-3:]]
                    
                    # Calculate word overlap
                    new_words = set(normalized_new.split())
                    for recent_query in normalized_recent:
                        recent_words = set(recent_query.split())
                        if len(new_words) > 0:
                            overlap = len(new_words & recent_words) / len(new_words)
                            if overlap > 0.7:  # More than 70% word overlap
                                log_with_prefix(
                                    f"⚠️ Query too similar (overlap={overlap:.0%}): '{natural_query}' vs '{recent_query}'",
                                    "DIVERSITY_CHECK"
                                )
                                # Force evolution by appending a unique aspect
                                unique_aspects = [
                                    "specific examples",
                                    "detailed methods", 
                                    "in 2025",
                                    "expert recommendations",
                                    "practical tips"
                                ]
                                natural_query = f"{natural_query.rstrip('?')} - focus on {unique_aspects[len(_query_hist) % len(unique_aspects)]}?"
                                log_with_prefix(f"Forced diversity: '{natural_query}'", "DIVERSITY_CHECK")
                                break
                
                _query_hist.append(natural_query)
                return do_search, natural_query
            
            return do_search, query
    except Exception as e:
        logger.error(f"Error parsing search decision: {e}")
    
    # Fallback: interpret any "true" token
    do_search = "true" in raw_response.lower()
    if not do_search:
        do_search = _apply_search_rate_floor()
    
    return do_search, ""


def _transform_to_natural_question(search_terms: str) -> str:
    """
    Transform keyword search terms into a natural human-like question.
    
    Args:
        search_terms: Keyword phrases from query evolution
        
    Returns:
        str: Natural question for web search
    """
    if not search_terms:
        return ""
    
    # Use LLM to transform keywords into natural questions
    transformation_prompt = f"""
Transform the following search keywords into a natural, human-like question that would be asked to a search engine.
The question should sound conversational and natural, not like a keyword list.

Search keywords: {search_terms}

Natural question:"""
    
    messages = [
        {"role": "system", "content": "You are a helpful assistant that transforms search keywords into natural, conversational questions."},
        {"role": "user", "content": transformation_prompt}
    ]
    
    try:
        natural_question = _ask_ollama(messages).strip()
        log_with_prefix(f"Question transformation: '{search_terms}' -> '{natural_question}'", "WEBSEARCH")
        return natural_question
    except Exception as e:
        logger.warning(f"Failed to transform search terms to natural question: {e}")
        # Fallback: use the original search terms
        return search_terms


def _apply_search_rate_floor() -> bool:
    """
    Apply a minimum search rate floor over recent history.
    
    Returns:
        bool: True if a search should be forced, False otherwise
    """
    # Get recent search history based on window size
    hist = list(_search_hist)[-SEARCH_WINDOW:] if SEARCH_WINDOW > 0 else list(_search_hist)
    
    # Calculate current search rate
    rate = (sum(1 for x in hist if x == "true") / len(hist)) if hist else 0.0
    
    # Check if we're below the floor
    deficit = max(0.0, SEARCH_FLOOR - rate)
    if deficit > 0.0:
        # Probabilistic adjustment
        coin = random.random()
        log_with_prefix(
            f"rate={rate:.2f} floor={SEARCH_FLOOR:.2f} deficit={deficit:.2f} coin={coin:.2f}", 
            "DECIDER_BIAS"
        )
        if coin < deficit:
            return True
    return False

def _adjust_query_for_deduplication(query: str) -> str:
    """
    Domain-agnostic query evolution that works for any research topic.
    
    Args:
        query: Original search query
        
    Returns:
        str: Evolved query that explores the topic more effectively
    """
    normalized_query = normalize_string_for_comparison(query)
    normalized_history = [normalize_string_for_comparison(q) for q in _query_hist]
    
    # Check if query needs evolution (duplicate or has history)
    is_duplicate = normalized_query in normalized_history
    has_history = len(_query_hist) > 1
    
    if is_duplicate or has_history:
        # Get context from past queries
        past_queries = []
        hist_list = list(_query_hist)
        for q in hist_list[-3:]:  # Last 3 queries for context
            past_queries.append(q)
        
        # Retrieve actual quality metrics from past searches
        results_context = {}
        if _query_hist:
            recent_query = _query_hist[-1]
            # Look up the actual quality score from memory
            try:
                past_search_docs = retrieve_from_memory(
                    query=f"Search query: {recent_query}", 
                    k=1, 
                    vector_type="search_query"
                )
                if past_search_docs:
                    metadata = past_search_docs[0].get("metadata", {})
                    actual_quality = metadata.get("result_quality", 2)
                    results_context["useful_count"] = actual_quality
                    log_with_prefix(f"Retrieved quality score for '{recent_query}': {actual_quality}", "QUERY_EVOLUTION")
                else:
                    # Fallback if not found
                    results_context["useful_count"] = 2
            except Exception as e:
                logger.warning(f"Failed to retrieve past search quality: {e}")
                results_context["useful_count"] = 2
        
        # Evolve using generic patterns
        evolved_query = _generic_evolver.evolve_query(query, past_queries, results_context)
        
        if evolved_query != query:
            log_with_prefix(f"Generic evolution: '{query}' -> '{evolved_query}'", "WEBSEARCH")
            
            # Update query history
            try:
                _query_hist.append(evolved_query)
                _suffix_hist.clear()  # Clear old suffix-based history
            except Exception as e:
                logger.warning(f"Failed to update query history: {e}")
            
            return evolved_query
    
    # Fallback to basic deduplication only for exact duplicates
    if is_duplicate:
        candidate_suffixes = [s for s in SUFFIX_VARIANTS 
                            if normalize_string_for_comparison(s) not in normalized_query]
        if candidate_suffixes:
            suffix = candidate_suffixes[0]
            adjusted_query = f"{query} {suffix}"
            _suffix_hist.append(suffix)
            log_with_prefix(f"Fallback evolution: '{query}' -> '{adjusted_query}'", "WEBSEARCH")
            return adjusted_query
    
    return query


def _fetch_memory_context(query: str = "") -> str:
    """
    Fetch context from memory for the current task.
    
    Args:
        query: Optional query for semantic search, defaults to recent docs
    
    Returns:
        str: Context text from memory
    """
    # Only retrieve task results and search results for task context
    task_docs = retrieve_from_memory(query=query, k=RECENT_DOCS_N, vector_type="task_result")
    search_docs = retrieve_from_memory(query=query, k=RECENT_DOCS_N, vector_type="search_result")
    docs = task_docs + search_docs
    
    if not docs:
        return ""
    
    return "\n\n".join(d["text"] for d in docs)


def _estimate_generic_quality(query: str, results: str) -> int:
    """Generic quality estimation that works for any domain"""
    quality_score = 0
    
    # Length heuristic (longer results often more comprehensive)
    if len(results) > 500:
        quality_score += 1
    
    # Structure heuristic (well-structured results often better)
    lines = results.split('\n')
    if len(lines) > 5:
        quality_score += 1
    
    # Diversity heuristic (mentions different aspects)
    unique_words = len(set(results.lower().split()))
    if unique_words > 50:
        quality_score += 1
    
    # Query coverage (results should mention query terms)
    query_terms = query.lower().split()
    matching_terms = sum(1 for term in query_terms if term in results.lower())
    if matching_terms >= len(query_terms) * 0.6:  # At least 60% match
        quality_score += 1
    
    return min(quality_score, 4)  # Cap at 4


def _perform_web_search(query: str) -> str:
    """
    Perform a web search with the given query.
    
    Args:
        query: Search query
        
    Returns:
        str: Web search results as formatted text
    """
    # Apply deduplication to avoid repeat searches
    adjusted_query = _adjust_query_for_deduplication(query)
    
    # Perform web search
    brief = web_brief(adjusted_query)
    if brief:
        log_with_prefix(f"TAVILY response length: {len(brief)}", "WEBSEARCH")
        
        # Generic quality estimation (works for any domain)
        useful_count = _estimate_generic_quality(adjusted_query, brief)
        
        # Store search query and results in vector database
        try:
            # Store search query separately with session tracking
            query_metadata = {
                "query": adjusted_query,
                "search_type": "web",
                "vector_type": "search_query",
                "timestamp": time.time(),
                "result_quality": useful_count,
                "session_id": _SESSION_ID  # Track which session created this query
            }
            add_to_memory(f"Search query: {adjusted_query}", query_metadata)
            
            # Store search results with session tracking
            search_metadata = {
                "query": adjusted_query,
                "result_count": len(brief.split('\n')) // 3,  # Approximate count
                "search_type": "web",
                "vector_type": "search_result",
                "timestamp": time.time(),
                "session_id": _SESSION_ID  # Track which session created this result
            }
            add_to_memory(f"Search query: {adjusted_query}\nResults: {brief[:500]}...", search_metadata)
        except Exception as e:
            logger.warning(f"Failed to store search in memory: {e}")
        
        return "WebBrief:\n" + brief
    else:
        log_with_prefix("No response from TAVILY", "WEBSEARCH")
        return ""


def agent_response(prompt: str, allow_web: bool = True) -> str:
    """
    Generate a response to the given prompt using the LLM.
    
    This function coordinates the web search decision, memory retrieval,
    and LLM interaction to generate a comprehensive response.
    
    Args:
        prompt: The input prompt/task
        allow_web: Whether to allow web searches
        
    Returns:
        The generated response from the LLM
    """
    web_context = ""
    memory_context = ""
    
    # Decide if web search is needed
    do_search, query = False, ""
    if allow_web and os.getenv("TAVILY_API_KEY"):
        do_search, query = _decide_search(prompt)
        log_with_prefix(f"Search decision: {do_search}, query='{query}'", "WEBSEARCH")
    
    # Track search decision for future decisions
    _search_hist.append("true" if do_search else "false")
    
    # Perform web search if needed
    if do_search and query:
        log_with_prefix(f"Query: Sent! query='{query}'", "WEBSEARCH")
        web_context = _perform_web_search(query)
    
    # Add memory context (separate from web context)
    memory_context = _fetch_memory_context(query=prompt)
    
    # Generate response with clearly separated contexts
    messages = _pack_messages(prompt, memory_context, web_context)
    log_with_prefix(f"Final Payload Bytes: {len(json.dumps(messages))}", "DEBUG")
    return _ask_ollama(messages)
