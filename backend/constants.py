"""
Configuration constants and magic numbers for the agentic-py backend.

This module centralizes all configuration values and magic numbers to improve
maintainability and readability of the codebase.
"""

# Text processing constants
TEXT_CHUNK_SIZE = 4000
MEMORY_SAMPLE_SIZE = 4
SEARCH_HISTORY_MAX_SIZE = 50
QUERY_HISTORY_MAX_SIZE = 5
SUFFIX_HISTORY_MAX_SIZE = 1

# Model configuration
DEFAULT_NUM_CTX = 2000
DEFAULT_NUM_KEEP = 1000
DEFAULT_RECENT_DOCS_N = 3
MAX_COMPLETION_TOKENS = 4096

# Search configuration
DEFAULT_SEARCH_FLOOR = 0.33
DEFAULT_SEARCH_WINDOW = 12
MAX_SEARCH_RATE = 0.7

# HTTP and retry configuration
DEFAULT_OLLAMA_HTTP_TIMEOUT = 600  # seconds
DEFAULT_OLLAMA_RETRIES = 3
MIN_RETRY_DELAY = 2  # seconds
MAX_RETRY_DELAY = 6  # seconds

# Task processing constants
DEFAULT_AGENT_TASK_TIMEOUT = 900  # seconds (15 minutes)
LEASE_TTL_SECONDS = 4 * 60  # 4 minutes
ERROR_MESSAGE_MAX_LENGTH = 500

# File processing
FILE_PROCESSING_CHUNK_SIZE = 4000

# Logging
LOG_FORMAT = '%(asctime)s - %(levelname)s - %(message)s'
DEFAULT_LOG_FILE = 'agentic_lab.log'

# HTTP status codes for retry logic
TRANSIENT_HTTP_STATUS_CODES = (499, 500, 502, 503, 504)

# Temperature and generation parameters
DEFAULT_TEMPERATURE = 0.1
DEFAULT_TOP_P = 0.9
DEFAULT_REPETITION_PENALTY = 1

# Vector database configuration
EMBEDDING_DIMENSION = 384
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"

# Web search configuration
WEB_SEARCH_TOP_K = 3

# Query suffix variants for deduplication
SUFFIX_VARIANTS = [
    "recent developments 2024-2025",
    "case studies and incident reports", 
    "peer-reviewed research and vendor advisories",
    "MITRE ATT&CK mapping and TTP variations",
    "defensive countermeasures and detection rules",
]

# System prompts
DEFAULT_SYSTEM_BRIEF = """
You are a blah blah default instructions

Insert context on what the agent works on and guildlines here or in your env file
"""

SEARCH_DECIDER_PROMPT = """
Return STRICT JSON only: {"do_search": true|false, "query": "<An explicit question here with a ? if needed, else empty>"}.
SEARCH_PRIOR is calculated as: (number of past do_search=true / total decisions) <= 0.7, or true if there is no history.
- If SEARCH_PRIOR is true, then you should set do_search=true unless the task is obviously internal-only (like code refactor, summarization, or formatting).
- If SEARCH_PRIOR is false, decide normally: use do_search=true only if you think more information would help the current task output.
- When generating a query, CREATE DIVERSE QUERIES that explore NEW aspects not covered in past results.
- Analyze knowledge gaps in past results and target those gaps specifically.
- Use specific, actionable queries like "What are the latest CVE exploits from APT10 in Q4 2024?" rather than broad queries.
- Phrase queries as explicit questions starting with "How", "What", "Why", "Which", "When" and always end with "?".
- AVOID repeating the same query patterns - check past search evolution and explore new angles.
"""

SYSTEM_MESSAGE_CONTENT = "You are a helpful AI."