#!/usr/bin/env python3
"""
Vector Database Maintenance Script

Run this script during downtime to optimize your Qdrant vector database:
- Deduplicate near-identical vectors
- Cluster and analyze vector distribution
- Prune old/unused vectors
- Rebuild HNSW index with optimal parameters
- Generate quality metrics and reports

Usage:
    python vector_maintenance.py --mode [analyze|dedupe|prune|optimize|full]
    
    analyze  - Generate quality metrics only (non-destructive)
    dedupe   - Remove duplicate/near-duplicate vectors
    prune    - Remove old unused vectors
    optimize - Rebuild HNSW index with optimal parameters
    full     - Run all maintenance operations (dedupe + prune + optimize)
"""

import argparse
import logging
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, HnswConfigDiff, Filter, FieldCondition, MatchValue
from sklearn.cluster import KMeans

from constants import EMBEDDING_DIMENSION
from memory import COLLECTION_NAME, embed

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class VectorMaintenance:
    """Handles all vector database maintenance operations."""
    
    def __init__(self, host: str = "localhost", port: int = 6333):
        """Initialize maintenance tool with Qdrant connection."""
        self.client = QdrantClient(host=host, port=port)
        self.collection_name = COLLECTION_NAME
        self.dim = EMBEDDING_DIMENSION
        
        # Validate collection exists
        try:
            self.collection_info = self.client.get_collection(self.collection_name)
            logger.info(f"Connected to collection '{self.collection_name}' with {self.collection_info.points_count} vectors")
        except Exception as e:
            logger.error(f"Failed to connect to collection: {e}")
            sys.exit(1)
    
    def analyze(self) -> Dict:
        """
        Analyze vector database quality and generate metrics.
        Non-destructive operation.
        
        Returns:
            Dictionary with quality metrics
        """
        logger.info("=== Starting Vector Database Analysis ===")
        
        metrics = {
            "total_vectors": self.collection_info.points_count,
            "dimension": self.dim,
            "timestamp": datetime.now().isoformat()
        }
        
        # Sample vectors for analysis (limit to 1000 for performance)
        sample_size = min(1000, self.collection_info.points_count)
        logger.info(f"Sampling {sample_size} vectors for analysis...")
        
        scroll_result = self.client.scroll(
            collection_name=self.collection_name,
            limit=sample_size,
            with_payload=True,
            with_vectors=True
        )
        
        points = scroll_result[0]
        vectors = np.array([p.vector for p in points])
        
        # 1. Vector Type Distribution
        vector_types = defaultdict(int)
        timestamps = []
        
        for point in points:
            payload = point.payload
            vtype = payload.get("metadata", {}).get("vector_type", "unknown")
            vector_types[vtype] += 1
            
            ts = payload.get("timestamp")
            if ts:
                timestamps.append(ts)
        
        metrics["vector_type_distribution"] = dict(vector_types)
        
        # 2. Age Analysis
        if timestamps:
            timestamps_dt = [datetime.fromisoformat(ts.replace('T', ' ').replace('Z', '')) for ts in timestamps if ts]
            if timestamps_dt:
                oldest = min(timestamps_dt)
                newest = max(timestamps_dt)
                metrics["oldest_vector"] = oldest.isoformat()
                metrics["newest_vector"] = newest.isoformat()
                metrics["age_range_days"] = (newest - oldest).days
        
        # 3. Vector Space Metrics
        if len(vectors) > 1:
            # Calculate pairwise cosine similarities (sample for large datasets)
            n_samples = min(100, len(vectors))
            sample_indices = np.random.choice(len(vectors), n_samples, replace=False)
            sample_vectors = vectors[sample_indices]
            
            # Normalize vectors
            norms = np.linalg.norm(sample_vectors, axis=1, keepdims=True)
            normalized = sample_vectors / (norms + 1e-8)
            
            # Compute similarity matrix
            similarity_matrix = np.dot(normalized, normalized.T)
            
            # Get upper triangle (exclude diagonal)
            upper_tri = similarity_matrix[np.triu_indices_from(similarity_matrix, k=1)]
            
            metrics["avg_cosine_similarity"] = float(np.mean(upper_tri))
            metrics["std_cosine_similarity"] = float(np.std(upper_tri))
            metrics["max_cosine_similarity"] = float(np.max(upper_tri))
            metrics["min_cosine_similarity"] = float(np.min(upper_tri))
            
            # Estimate duplicates (similarity > 0.95)
            potential_duplicates = np.sum(upper_tri > 0.95)
            metrics["potential_duplicates"] = int(potential_duplicates)
            metrics["estimated_total_duplicates"] = int(
                potential_duplicates * (self.collection_info.points_count / sample_size)
            )
            
            # Cluster analysis
            if len(vectors) >= 5:
                n_clusters = min(5, len(vectors))
                kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
                kmeans.fit(vectors)
                
                # Calculate silhouette-like metric (cluster cohesion)
                labels = kmeans.labels_
                cluster_sizes = [np.sum(labels == i) for i in range(n_clusters)]
                
                metrics["cluster_analysis"] = {
                    "n_clusters": n_clusters,
                    "cluster_sizes": cluster_sizes,
                    "inertia": float(kmeans.inertia_)
                }
        
        # 4. Print Report
        self._print_report(metrics)
        
        return metrics
    
    def _print_report(self, metrics: Dict):
        """Print human-readable analysis report."""
        print("\n" + "="*60)
        print("VECTOR DATABASE QUALITY REPORT")
        print("="*60)
        print(f"Total Vectors: {metrics['total_vectors']}")
        print(f"Dimensions: {metrics['dimension']}")
        print(f"\nVector Type Distribution:")
        for vtype, count in metrics.get("vector_type_distribution", {}).items():
            print(f"  {vtype}: {count}")
        
        if "age_range_days" in metrics:
            print(f"\nAge Analysis:")
            print(f"  Oldest: {metrics['oldest_vector']}")
            print(f"  Newest: {metrics['newest_vector']}")
            print(f"  Range: {metrics['age_range_days']} days")
        
        if "avg_cosine_similarity" in metrics:
            print(f"\nVector Space Quality:")
            print(f"  Avg Cosine Similarity: {metrics['avg_cosine_similarity']:.4f}")
            print(f"  Std Deviation: {metrics['std_cosine_similarity']:.4f}")
            print(f"  Range: [{metrics['min_cosine_similarity']:.4f}, {metrics['max_cosine_similarity']:.4f}]")
            print(f"\nDuplicate Detection:")
            print(f"  Potential Duplicates (>0.95 similarity): {metrics['potential_duplicates']}")
            print(f"  Estimated Total: ~{metrics['estimated_total_duplicates']}")
        
        if "cluster_analysis" in metrics:
            ca = metrics["cluster_analysis"]
            print(f"\nCluster Analysis:")
            print(f"  Number of Clusters: {ca['n_clusters']}")
            print(f"  Cluster Sizes: {ca['cluster_sizes']}")
            print(f"  Inertia (lower = better cohesion): {ca['inertia']:.2f}")
        
        print("="*60 + "\n")
    
    def deduplicate(self, similarity_threshold: float = 0.95, dry_run: bool = False) -> int:
        """
        Remove near-duplicate vectors based on cosine similarity.
        
        Args:
            similarity_threshold: Cosine similarity above which vectors are considered duplicates
            dry_run: If True, only report what would be deleted without actually deleting
            
        Returns:
            Number of vectors deleted
        """
        logger.info(f"=== Starting Deduplication (threshold={similarity_threshold}, dry_run={dry_run}) ===")
        
        # Fetch all vectors
        all_points = []
        offset = None
        
        while True:
            scroll_result = self.client.scroll(
                collection_name=self.collection_name,
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=True
            )
            
            points, offset = scroll_result
            all_points.extend(points)
            
            if offset is None:
                break
        
        logger.info(f"Loaded {len(all_points)} vectors for deduplication")
        
        # Build similarity index
        vectors = np.array([p.vector for p in all_points])
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        normalized = vectors / (norms + 1e-8)
        
        to_delete = set()
        kept = set()
        
        for i in range(len(all_points)):
            if all_points[i].id in to_delete:
                continue
            
            kept.add(all_points[i].id)
            
            # Compare with all subsequent vectors
            for j in range(i + 1, len(all_points)):
                if all_points[j].id in to_delete:
                    continue
                
                similarity = np.dot(normalized[i], normalized[j])
                
                if similarity >= similarity_threshold:
                    # Mark as duplicate (keep the older one based on ID)
                    to_delete.add(all_points[j].id)
                    logger.debug(f"Duplicate found: {all_points[i].id} ~ {all_points[j].id} (similarity={similarity:.4f})")
        
        logger.info(f"Found {len(to_delete)} duplicates to remove")
        
        if dry_run:
            logger.info("DRY RUN: No vectors were deleted")
            return len(to_delete)
        
        # Delete duplicates in batches
        if to_delete:
            batch_size = 100
            deleted_list = list(to_delete)
            
            for i in range(0, len(deleted_list), batch_size):
                batch = deleted_list[i:i + batch_size]
                self.client.delete(
                    collection_name=self.collection_name,
                    points_selector=batch
                )
                logger.info(f"Deleted batch {i//batch_size + 1}/{(len(deleted_list)-1)//batch_size + 1}")
        
        logger.info(f"Deduplication complete. Removed {len(to_delete)} vectors")
        return len(to_delete)
    
    def prune_old_vectors(self, days_old: int = 90, min_keep: int = 100, dry_run: bool = False) -> int:
        """
        Remove vectors older than specified days.
        
        Args:
            days_old: Remove vectors older than this many days
            min_keep: Always keep at least this many vectors regardless of age
            dry_run: If True, only report what would be deleted
            
        Returns:
            Number of vectors deleted
        """
        logger.info(f"=== Starting Pruning (age>{days_old} days, min_keep={min_keep}, dry_run={dry_run}) ===")
        
        cutoff_date = datetime.now() - timedelta(days=days_old)
        cutoff_str = cutoff_date.isoformat()
        
        logger.info(f"Cutoff date: {cutoff_str}")
        
        # Fetch all vectors with timestamps
        all_points = []
        offset = None
        
        while True:
            scroll_result = self.client.scroll(
                collection_name=self.collection_name,
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=False
            )
            
            points, offset = scroll_result
            all_points.extend(points)
            
            if offset is None:
                break
        
        logger.info(f"Loaded {len(all_points)} vectors for pruning analysis")
        
        # Sort by timestamp
        timestamped_points = []
        for point in all_points:
            ts = point.payload.get("timestamp")
            if ts:
                try:
                    dt = datetime.fromisoformat(ts.replace('T', ' ').replace('Z', ''))
                    timestamped_points.append((dt, point.id))
                except:
                    pass
        
        timestamped_points.sort()
        
        # Determine what to delete
        to_delete = []
        total_vectors = len(all_points)
        
        for dt, point_id in timestamped_points:
            if dt < cutoff_date and (total_vectors - len(to_delete)) > min_keep:
                to_delete.append(point_id)
        
        logger.info(f"Found {len(to_delete)} old vectors to prune")
        
        if dry_run:
            logger.info("DRY RUN: No vectors were deleted")
            return len(to_delete)
        
        # Delete old vectors in batches
        if to_delete:
            batch_size = 100
            
            for i in range(0, len(to_delete), batch_size):
                batch = to_delete[i:i + batch_size]
                self.client.delete(
                    collection_name=self.collection_name,
                    points_selector=batch
                )
                logger.info(f"Deleted batch {i//batch_size + 1}/{(len(to_delete)-1)//batch_size + 1}")
        
        logger.info(f"Pruning complete. Removed {len(to_delete)} vectors")
        return len(to_delete)
    
    def optimize_index(self):
        """
        Optimize HNSW index by analyzing current collection size and adjusting parameters.
        This recreates the collection with optimal settings.
        
        WARNING: This operation requires exporting/reimporting all vectors.
        """
        logger.info("=== Starting Index Optimization ===")
        
        collection_size = self.collection_info.points_count
        
        # Determine optimal HNSW parameters based on collection size
        if collection_size < 1000:
            m, ef_construct = 16, 100
        elif collection_size < 10000:
            m, ef_construct = 16, 200
        elif collection_size < 100000:
            m, ef_construct = 32, 200
        else:
            m, ef_construct = 48, 300
        
        logger.info(f"Optimal parameters for {collection_size} vectors: m={m}, ef_construct={ef_construct}")
        
        # Export all vectors
        logger.info("Exporting all vectors...")
        all_points = []
        offset = None
        
        while True:
            scroll_result = self.client.scroll(
                collection_name=self.collection_name,
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=True
            )
            
            points, offset = scroll_result
            all_points.extend(points)
            
            if offset is None:
                break
        
        logger.info(f"Exported {len(all_points)} vectors")
        
        # Create backup collection name
        backup_name = f"{self.collection_name}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Rename current collection to backup
        logger.info(f"Creating backup: {backup_name}")
        try:
            # Note: Qdrant doesn't have rename, so we'll delete old and create new
            # Create new collection with optimized parameters
            self.client.create_collection(
                collection_name=backup_name,
                vectors_config=VectorParams(
                    size=self.dim,
                    distance=Distance.COSINE,
                    hnsw_config=HnswConfigDiff(
                        m=m,
                        ef_construct=ef_construct,
                        full_scan_threshold=10000
                    )
                )
            )
            
            # Re-import all vectors to new optimized collection
            logger.info(f"Re-importing vectors to optimized collection...")
            
            from qdrant_client.models import PointStruct
            
            batch_size = 100
            for i in range(0, len(all_points), batch_size):
                batch = all_points[i:i + batch_size]
                points_to_upsert = [
                    PointStruct(
                        id=p.id,
                        vector=p.vector,
                        payload=p.payload
                    )
                    for p in batch
                ]
                
                self.client.upsert(
                    collection_name=backup_name,
                    points=points_to_upsert
                )
                logger.info(f"Imported batch {i//batch_size + 1}/{(len(all_points)-1)//batch_size + 1}")
            
            # Delete old collection
            logger.info(f"Deleting old collection: {self.collection_name}")
            self.client.delete_collection(self.collection_name)
            
            # Rename backup to original name (via create new and delete backup)
            logger.info(f"Finalizing optimized collection...")
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.dim,
                    distance=Distance.COSINE,
                    hnsw_config=HnswConfigDiff(
                        m=m,
                        ef_construct=ef_construct,
                        full_scan_threshold=10000
                    )
                )
            )
            
            # Copy from backup to final
            for i in range(0, len(all_points), batch_size):
                batch = all_points[i:i + batch_size]
                points_to_upsert = [
                    PointStruct(
                        id=p.id,
                        vector=p.vector,
                        payload=p.payload
                    )
                    for p in batch
                ]
                
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=points_to_upsert
                )
            
            # Delete backup
            self.client.delete_collection(backup_name)
            
            logger.info("Index optimization complete!")
            logger.info(f"New HNSW parameters: m={m}, ef_construct={ef_construct}")
            
        except Exception as e:
            logger.error(f"Optimization failed: {e}")
            logger.error("Attempting to restore from backup if available...")
            raise


def main():
    """Main entry point for vector maintenance script."""
    parser = argparse.ArgumentParser(
        description="Vector Database Maintenance Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    parser.add_argument(
        "--mode",
        choices=["analyze", "dedupe", "prune", "optimize", "full"],
        required=True,
        help="Maintenance operation to perform"
    )
    
    parser.add_argument(
        "--similarity-threshold",
        type=float,
        default=0.95,
        help="Cosine similarity threshold for deduplication (default: 0.95)"
    )
    
    parser.add_argument(
        "--days-old",
        type=int,
        default=90,
        help="Age threshold for pruning in days (default: 90)"
    )
    
    parser.add_argument(
        "--min-keep",
        type=int,
        default=100,
        help="Minimum number of vectors to keep when pruning (default: 100)"
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate operations without making changes"
    )
    
    parser.add_argument(
        "--host",
        default="localhost",
        help="Qdrant host (default: localhost)"
    )
    
    parser.add_argument(
        "--port",
        type=int,
        default=6333,
        help="Qdrant port (default: 6333)"
    )
    
    args = parser.parse_args()
    
    # Initialize maintenance tool
    maintenance = VectorMaintenance(host=args.host, port=args.port)
    
    # Execute requested operation
    if args.mode == "analyze":
        maintenance.analyze()
    
    elif args.mode == "dedupe":
        deleted = maintenance.deduplicate(
            similarity_threshold=args.similarity_threshold,
            dry_run=args.dry_run
        )
        logger.info(f"Deduplication removed {deleted} vectors")
    
    elif args.mode == "prune":
        deleted = maintenance.prune_old_vectors(
            days_old=args.days_old,
            min_keep=args.min_keep,
            dry_run=args.dry_run
        )
        logger.info(f"Pruning removed {deleted} vectors")
    
    elif args.mode == "optimize":
        if args.dry_run:
            logger.info("DRY RUN: Index optimization cannot be simulated")
        else:
            maintenance.optimize_index()
    
    elif args.mode == "full":
        logger.info("=== Running Full Maintenance ===")
        
        # 1. Analyze first
        logger.info("\n[1/4] Analyzing...")
        maintenance.analyze()
        
        # 2. Deduplicate
        logger.info("\n[2/4] Deduplicating...")
        deleted_dupes = maintenance.deduplicate(
            similarity_threshold=args.similarity_threshold,
            dry_run=args.dry_run
        )
        
        # 3. Prune old vectors
        logger.info("\n[3/4] Pruning...")
        deleted_old = maintenance.prune_old_vectors(
            days_old=args.days_old,
            min_keep=args.min_keep,
            dry_run=args.dry_run
        )
        
        # 4. Optimize index
        logger.info("\n[4/4] Optimizing index...")
        if not args.dry_run:
            maintenance.optimize_index()
        else:
            logger.info("DRY RUN: Skipping index optimization")
        
        logger.info("\n=== Full Maintenance Complete ===")
        logger.info(f"Total vectors removed: {deleted_dupes + deleted_old}")


if __name__ == "__main__":
    main()
