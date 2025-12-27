import logging
import os
import threading
import uuid
from collections import defaultdict
from typing import Any, Optional

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, HnswConfigDiff

from constants import EMBEDDING_DIMENSION, EMBEDDING_MODEL

# Get logger for this module
logger = logging.getLogger("agentic_lab.memory")

# Conditional import for optional ascii_art module
ascii_art: Any = None
HAS_ASCII_ART = False
try:
    import ascii_art as _ascii_art
    ascii_art = _ascii_art
    HAS_ASCII_ART = True
except ImportError:
    pass

# Global embedding model cache
_embedding_model = None

# ---- Settings ----
DIM = EMBEDDING_DIMENSION
COLLECTION_NAME = "agent_memory"

# ---- Qdrant client ----
client = QdrantClient(host="localhost", port=6333)

# Ensure collection exists
try:
    collections = client.get_collections().collections
    collection_names = [c.name for c in collections]
    if COLLECTION_NAME not in collection_names:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=DIM, 
                distance=Distance.COSINE,
                hnsw_config=HnswConfigDiff(
                    m=16,              # Number of connections per node (16 is good balance)
                    ef_construct=100,  # Quality during index construction (higher = better)
                    full_scan_threshold=10000  # Use HNSW when collection exceeds this size
                )
            )
        )
        logger.info(f"Created collection: {COLLECTION_NAME} with HNSW indexing")
except Exception as e:
    logger.error(f"Error initializing collection: {e}", exc_info=True)

# ----- knowledge graph -------
knowledge_graph = defaultdict(list)
node_metadata = {}

# Thread safety for memory operations
_memory_lock = threading.Lock()

def add_node(node_id: str, node_type="task", label=None):
    node_metadata[node_id] = {"type": node_type, "label": label or node_id}

def add_relationship(source_id: str, target_id: str, relation_type="related"):
    knowledge_graph[source_id].append({"target": target_id, "type": relation_type})
    if source_id not in node_metadata:
        add_node(source_id)
    if target_id not in node_metadata:
        add_node(target_id)

def get_knowledge_graph():
    # Include ALL nodes from node_metadata, not just those with edges
    nodes = [
        {"id": node_id, "type": meta["type"], "label": meta["label"]} 
        for node_id, meta in node_metadata.items()
    ]
    edges = []
    for src, targets in knowledge_graph.items():
        for t in targets:
            edges.append({"source": src, "target": t["target"], "type": t["type"]})
    return {"nodes": nodes, "links": edges}

# --------

def embed(text: str) -> np.ndarray:
    """Generate embeddings using HuggingFace BGE model."""
    try:
        from langchain_community.embeddings import HuggingFaceBgeEmbeddings
        
        # Cache the model globally
        global _embedding_model
        if _embedding_model is None:
            _embedding_model = HuggingFaceBgeEmbeddings(
                model_name=EMBEDDING_MODEL,
                model_kwargs={'device': 'cpu'},
                encode_kwargs={'normalize_embeddings': True}
            )
            logger.info("Loaded HuggingFace BGE model")
        
        # Generate embedding
        embedding = _embedding_model.embed_query(text[:8000])
        embedding = np.array(embedding, dtype="float32")
        
        # Ensure correct dimensions
        if len(embedding) != DIM:
            logger.warning(f"BGE embedding is {len(embedding)} dims but expected {DIM}")
            # Pad or truncate to match expected dimension
            if len(embedding) < DIM:
                embedding = np.pad(embedding, (0, DIM - len(embedding)), 'constant')
            else:
                embedding = embedding[:DIM]
        
        return embedding
        
    except ImportError:
        logger.warning("HuggingFaceBgeEmbeddings not available, using fallback")
    except Exception as e:
        logger.warning(f"BGE embedding failed: {e}, using fallback", exc_info=True)
    
    # Fallback: Hash-based deterministic pseudo-embeddings
    import hashlib
    hash_obj = hashlib.sha256(text.encode('utf-8'))
    hash_bytes = hash_obj.digest()
    # Expand hash to create pseudo-embedding
    np.random.seed(int.from_bytes(hash_bytes[:4], 'big'))
    embedding = np.random.randn(DIM).astype("float32")
    # Normalize to unit vector
    embedding = embedding / (np.linalg.norm(embedding) + 1e-8)
    return embedding

# Qdrant handles persistence automatically, no manual save needed

def metadata_store() -> dict:
    """Return metadata store information for Qdrant."""
    try:
        # Get collection info from Qdrant
        collection_info = client.get_collection(COLLECTION_NAME)
        return {
            "collection_name": COLLECTION_NAME,
            "vector_count": collection_info.points_count,
            "vector_dim": DIM,
            "storage_type": "qdrant"
        }
    except Exception as e:
        logger.error(f"Error getting collection info: {e}", exc_info=True)
        return {
            "collection_name": COLLECTION_NAME,
            "vector_count": 0,
            "vector_dim": DIM,
            "storage_type": "qdrant"
        }

def id_lookup(point_id: str) -> dict:
    """Look up a point by ID in Qdrant."""
    try:
        result = client.retrieve(
            collection_name=COLLECTION_NAME,
            ids=[point_id],
            with_payload=True
        )
        if result:
            point = result[0]
            return {
                "id": point.id,
                "payload": point.payload,
                "found": True
            }
        return {"found": False}
    except Exception as e:
        logger.error(f"Error looking up point {point_id}: {e}", exc_info=True)
        return {"found": False}

def add_to_memory(text: str, metadata: Optional[dict] = None) -> str:
    """
    Add text to memory with optional metadata.
    
    Args:
        text: Text content to store.
        metadata: Optional metadata dictionary to associate with the text.
        
    Returns:
        The unique point ID of the added entry.
    """
    with _memory_lock:
        # Generate unique ID
        point_id = str(uuid.uuid4())
        
        # Generate embedding
        vec = embed(text)
        
        # Prepare metadata with standardized vector_type
        metadata_dict = metadata or {}
        
        # Determine vector_type based on metadata content
        if not metadata_dict.get("vector_type"):
            if "task_id" in metadata_dict:
                metadata_dict["vector_type"] = "task_result"
            elif "filename" in metadata_dict:
                metadata_dict["vector_type"] = "document_chunk"
            elif "search_type" in metadata_dict:
                metadata_dict["vector_type"] = "search_result"
            elif "query" in metadata_dict:
                metadata_dict["vector_type"] = "search_query"
            else:
                metadata_dict["vector_type"] = "general"
        
        # Prepare payload
        payload = {
            "text": text,
            "metadata": metadata_dict,
            "timestamp": np.datetime64('now').astype(str)
        }
        
        # Add to Qdrant
        client.upsert(
            collection_name=COLLECTION_NAME,
            points=[
                PointStruct(
                    id=point_id,
                    vector=vec.tolist(),
                    payload=payload
                )
            ]
        )
        
        try:
            if HAS_ASCII_ART:
                ascii_art.memory_operation("add", 1)
        except Exception as e:
            # Fallback to logging if ASCII fails
            logger.debug(f"ASCII art display failed, using text fallback: {e}")
        
        logger.info(f"Added doc id={point_id}, text_length={len(text)}, metadata={metadata_dict}")
        return point_id

def retrieve_from_memory(query: str = "", k: int = 5, vector_type: Optional[str] = None) -> list:
    """
    Retrieve memory entries by semantic search or recency.
    
    Args:
        query: Search query. If empty, returns most recent entries.
        k: Number of entries to retrieve.
        vector_type: Optional filter by vector type (task_result, document_chunk, etc.).
        
    Returns:
        List of memory entries with scores and metadata.
    """
    if not query:
        # Return most recent k docs - without timestamp ordering for now
        try:
            scroll_result = client.scroll(
                collection_name=COLLECTION_NAME,
                limit=k,
                with_payload=True,
                with_vectors=False
            )
            results = []
            for point in scroll_result[0]:
                payload = point.payload
                # Filter by vector_type if specified
                metadata = payload.get("metadata", {}) if payload else {}
                if vector_type and metadata.get("vector_type") != vector_type:
                    continue
                results.append({
                    "id": point.id,
                    "score": None,
                    "text": payload.get("text", "") if payload else "",
                    "metadata": metadata
                })
            return results
        except Exception as e:
            logger.error(f"Error retrieving recent docs: {e}", exc_info=True)
            return []

    # Semantic search with query
    qvec = embed(query)
    search_result = client.search(
        collection_name=COLLECTION_NAME,
        query_vector=qvec.tolist(),
        limit=k,
        with_payload=True
    )
    
    results = []
    for hit in search_result:
        payload = hit.payload
        # Filter by vector_type if specified
        metadata = payload.get("metadata", {}) if payload else {}
        if vector_type and metadata.get("vector_type") != vector_type:
            continue
        results.append({
            "id": hit.id,
            "score": hit.score,
            "text": payload.get("text", "") if payload else "",
            "metadata": metadata
        })
    return results
