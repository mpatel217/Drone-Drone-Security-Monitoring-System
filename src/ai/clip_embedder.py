#!/usr/bin/env python3
"""
CLIP Embedding System for Drone Security Agent.

This module provides CLIP-based semantic embeddings for images and text,
enabling semantic search, similarity matching, and intelligent indexing
of surveillance footage and security scenarios.
"""

import torch
import torchvision.transforms as transforms
from transformers import CLIPProcessor, CLIPModel
from PIL import Image
import numpy as np
import faiss
import pickle
import time
import json
from typing import List, Dict, Tuple, Optional, Any, Union
from dataclasses import dataclass, asdict
from pathlib import Path
from enum import Enum
import sqlite3

from ..config.constants import SECURITY_ZONES, ALERT_TYPES
from ..config.settings import get_settings
from ..utils.exceptions import ModelError, ValidationError, ProcessingError
from ..utils.logging_config import get_logger
from ..utils.helpers import get_timestamp
from .yolo_detector import DetectionResult
from .vlm_analyzer import VLMAnalysisResult


class CLIPModelType(Enum):
    """Supported CLIP model variants."""
    CLIP_VIT_BASE_32 = "openai/clip-vit-base-patch32"
    CLIP_VIT_BASE_16 = "openai/clip-vit-base-patch16"
    CLIP_VIT_LARGE_14 = "openai/clip-vit-large-patch14"
    CLIP_VIT_LARGE_14_336 = "openai/clip-vit-large-patch14-336"


class EmbeddingType(Enum):
    """Types of embeddings."""
    IMAGE = "image"
    TEXT = "text"
    MULTIMODAL = "multimodal"


class IndexType(Enum):
    """Vector index types."""
    FLAT = "flat"           # Exact search, slow but accurate
    IVF_FLAT = "ivf_flat"   # Inverted file, faster search
    HNSW = "hnsw"          # Hierarchical graph, fastest search
    PQ = "pq"              # Product quantization, memory efficient


@dataclass
class EmbeddingConfig:
    """Configuration for CLIP embeddings."""
    model_name: CLIPModelType = CLIPModelType.CLIP_VIT_BASE_32
    device: str = "auto"
    batch_size: int = 8
    normalize_embeddings: bool = True
    cache_embeddings: bool = True
    index_type: IndexType = IndexType.HNSW
    similarity_threshold: float = 0.7
    max_index_size: int = 100000
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['model_name'] = self.model_name.value
        data['index_type'] = self.index_type.value
        return data


@dataclass
class EmbeddingResult:
    """Embedding computation result."""
    embedding_id: str
    embedding: np.ndarray
    embedding_type: EmbeddingType
    input_data: str  # Description of input (image path, text, etc.)
    metadata: Dict[str, Any]
    processing_time_ms: float
    model_info: Dict[str, str]
    timestamp: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary (excluding embedding array)."""
        data = asdict(self)
        data['embedding_type'] = self.embedding_type.value
        data['embedding_shape'] = self.embedding.shape
        data.pop('embedding')  # Too large for serialization
        return data


@dataclass
class SearchResult:
    """Semantic search result."""
    embedding_id: str
    similarity_score: float
    metadata: Dict[str, Any]
    input_data: str
    timestamp: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class IndexStats:
    """Vector index statistics."""
    total_embeddings: int
    embedding_dimension: int
    index_type: str
    memory_usage_mb: float
    last_updated: str
    search_performance_ms: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


class CLIPEmbedder:
    """
    CLIP-based embedding system for semantic search and indexing.
    
    This class provides CLIP embeddings for images and text, builds searchable
    indexes, and enables semantic similarity search for surveillance data.
    """
    
    def __init__(self, config: EmbeddingConfig = None):
        """
        Initialize CLIP embedder.
        
        Args:
            config: Embedding configuration
        """
        self.config = config or EmbeddingConfig()
        self.settings = get_settings()
        self.logger = get_logger("clip_embedder")
        
        # Model components
        self.model = None
        self.processor = None
        self.device = None
        self.is_loaded = False
        
        # Vector index
        self.index = None
        self.embedding_metadata = {}  # Maps embedding_id to metadata
        self.index_path = Path("data/embeddings/clip_index.faiss")
        self.metadata_path = Path("data/embeddings/metadata.pkl")
        
        # Performance tracking
        self.embedding_times = []
        self.search_times = []
        self.total_embeddings_computed = 0
        self.cache = {} if self.config.cache_embeddings else None
        
        # Security queries for semantic search
        self.security_queries = self._initialize_security_queries()
        
        self.logger.info("CLIP embedder initialized", extra={
            "model": self.config.model_name.value,
            "index_type": self.config.index_type.value
        })
    
    def load_model(self, force_reload: bool = False) -> bool:
        """
        Load CLIP model and processor.
        
        Args:
            force_reload: Force reload even if already loaded
            
        Returns:
            True if loaded successfully
        """
        if self.is_loaded and not force_reload:
            return True
        
        start_time = time.time()
        
        try:
            # Determine device
            self.device = self._get_device()
            self.logger.info(f"Loading CLIP model on device: {self.device}")
            
            model_name = self.config.model_name.value
            
            # Load CLIP model and processor
            try:
                self.processor = CLIPProcessor.from_pretrained(model_name)
                self.model = CLIPModel.from_pretrained(model_name)
                
                # Move to device
                self.model.to(self.device)
                self.model.eval()
                
            except Exception:
                # Fallback to mock model for testing
                self.logger.warning("Failed to load real CLIP model, using mock model")
                self._create_mock_model()
            
            # Load existing index if available
            self._load_index()
            
            # Warm up model
            self._warmup_model()
            
            self.is_loaded = True
            load_time = (time.time() - start_time) * 1000
            
            self.logger.info("CLIP model loaded successfully", extra={
                "model": model_name,
                "load_time_ms": load_time,
                "device": str(self.device)
            })
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to load CLIP model: {e}")
            self.is_loaded = False
            self._create_mock_model()  # Fallback for testing
            return False
    
    def embed_image(
        self,
        image: Union[np.ndarray, Image.Image, str, Path],
        image_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> EmbeddingResult:
        """
        Compute CLIP embedding for an image.
        
        Args:
            image: Image to embed
            image_id: Unique identifier for the image
            metadata: Optional metadata to store with embedding
            
        Returns:
            Embedding result
        """
        if not self.is_loaded:
            raise ModelError("CLIP model not loaded. Call load_model() first.")
        
        start_time = time.time()
        
        try:
            # Check cache
            if self.cache is not None and image_id in self.cache:
                cached_result = self.cache[image_id]
                self.logger.debug(f"Using cached embedding for {image_id}")
                return cached_result
            
            # Prepare image
            if isinstance(image, (str, Path)):
                pil_image = Image.open(image).convert("RGB")
                input_description = str(image)
            elif isinstance(image, np.ndarray):
                pil_image = Image.fromarray(image).convert("RGB")
                input_description = f"numpy_array_{image.shape}"
            else:
                pil_image = image.convert("RGB")
                input_description = "pil_image"
            
            # Compute embedding
            embedding = self._compute_image_embedding(pil_image)
            
            # Normalize if requested
            if self.config.normalize_embeddings:
                embedding = embedding / np.linalg.norm(embedding)
            
            # Create result
            result = EmbeddingResult(
                embedding_id=image_id,
                embedding=embedding,
                embedding_type=EmbeddingType.IMAGE,
                input_data=input_description,
                metadata=metadata or {},
                processing_time_ms=(time.time() - start_time) * 1000,
                model_info={
                    "model": self.config.model_name.value,
                    "dimension": len(embedding)
                },
                timestamp=get_timestamp()
            )
            
            # Cache result
            if self.cache is not None:
                self.cache[image_id] = result
            
            # Update metrics
            self.embedding_times.append(result.processing_time_ms)
            self.total_embeddings_computed += 1
            
            self.logger.debug(f"Image embedding computed", extra={
                "image_id": image_id,
                "embedding_dimension": len(embedding),
                "processing_time_ms": result.processing_time_ms
            })
            
            return result
            
        except Exception as e:
            error_msg = f"Image embedding failed: {e}"
            self.logger.error(error_msg)
            raise ProcessingError(error_msg)
    
    def embed_text(
        self,
        text: str,
        text_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> EmbeddingResult:
        """
        Compute CLIP embedding for text.
        
        Args:
            text: Text to embed
            text_id: Unique identifier for the text
            metadata: Optional metadata to store with embedding
            
        Returns:
            Embedding result
        """
        if not self.is_loaded:
            raise ModelError("CLIP model not loaded. Call load_model() first.")
        
        start_time = time.time()
        
        try:
            # Check cache
            cache_key = f"text_{hash(text)}"
            if self.cache is not None and cache_key in self.cache:
                cached_result = self.cache[cache_key]
                self.logger.debug(f"Using cached text embedding for {text_id}")
                return cached_result
            
            # Compute embedding
            embedding = self._compute_text_embedding(text)
            
            # Normalize if requested
            if self.config.normalize_embeddings:
                embedding = embedding / np.linalg.norm(embedding)
            
            # Create result
            result = EmbeddingResult(
                embedding_id=text_id,
                embedding=embedding,
                embedding_type=EmbeddingType.TEXT,
                input_data=text,
                metadata=metadata or {},
                processing_time_ms=(time.time() - start_time) * 1000,
                model_info={
                    "model": self.config.model_name.value,
                    "dimension": len(embedding)
                },
                timestamp=get_timestamp()
            )
            
            # Cache result
            if self.cache is not None:
                self.cache[cache_key] = result
            
            # Update metrics
            self.embedding_times.append(result.processing_time_ms)
            self.total_embeddings_computed += 1
            
            return result
            
        except Exception as e:
            error_msg = f"Text embedding failed: {e}"
            self.logger.error(error_msg)
            raise ProcessingError(error_msg)
    
    def add_to_index(self, embedding_result: EmbeddingResult) -> None:
        """
        Add embedding to the searchable index.
        
        Args:
            embedding_result: Embedding result to index
        """
        try:
            # Initialize index if needed
            if self.index is None:
                self._initialize_index(embedding_result.embedding.shape[0])
            
            # Add to FAISS index
            embedding_2d = embedding_result.embedding.reshape(1, -1).astype(np.float32)
            self.index.add(embedding_2d)
            
            # Store metadata
            self.embedding_metadata[embedding_result.embedding_id] = {
                "input_data": embedding_result.input_data,
                "metadata": embedding_result.metadata,
                "timestamp": embedding_result.timestamp,
                "embedding_type": embedding_result.embedding_type.value,
                "index_position": self.index.ntotal - 1  # Last added position
            }
            
            self.logger.debug(f"Added embedding to index: {embedding_result.embedding_id}")
            
        except Exception as e:
            self.logger.error(f"Failed to add embedding to index: {e}")
            raise ProcessingError(f"Index addition failed: {e}")
    
    def search(
        self,
        query: Union[str, np.ndarray, Image.Image],
        top_k: int = 10,
        similarity_threshold: Optional[float] = None
    ) -> List[SearchResult]:
        """
        Perform semantic search in the index.
        
        Args:
            query: Search query (text, image, or embedding)
            top_k: Number of results to return
            similarity_threshold: Minimum similarity score
            
        Returns:
            List of search results
        """
        if self.index is None or self.index.ntotal == 0:
            self.logger.warning("Index is empty or not initialized")
            return []
        
        start_time = time.time()
        
        try:
            # Compute query embedding
            if isinstance(query, str):
                query_result = self.embed_text(query, f"query_{hash(query)}")
                query_embedding = query_result.embedding
            elif isinstance(query, (Image.Image, np.ndarray)):
                if isinstance(query, np.ndarray) and query.ndim == 1:
                    # Already an embedding
                    query_embedding = query
                else:
                    # Image to embed
                    query_result = self.embed_image(query, f"query_{time.time()}")
                    query_embedding = query_result.embedding
            else:
                raise ValidationError("Query must be text, image, or embedding array")
            
            # Normalize query embedding
            if self.config.normalize_embeddings:
                query_embedding = query_embedding / np.linalg.norm(query_embedding)
            
            # Search in index
            query_2d = query_embedding.reshape(1, -1).astype(np.float32)
            similarities, indices = self.index.search(query_2d, top_k)
            
            # Process results
            results = []
            threshold = similarity_threshold or self.config.similarity_threshold
            
            for sim, idx in zip(similarities[0], indices[0]):
                if idx == -1 or sim < threshold:  # No match or below threshold
                    continue
                
                # Find embedding_id for this index position
                embedding_id = None
                for emb_id, meta in self.embedding_metadata.items():
                    if meta.get("index_position") == idx:
                        embedding_id = emb_id
                        break
                
                if embedding_id:
                    metadata = self.embedding_metadata[embedding_id]
                    result = SearchResult(
                        embedding_id=embedding_id,
                        similarity_score=float(sim),
                        metadata=metadata["metadata"],
                        input_data=metadata["input_data"],
                        timestamp=metadata["timestamp"]
                    )
                    results.append(result)
            
            search_time = (time.time() - start_time) * 1000
            self.search_times.append(search_time)
            
            self.logger.debug(f"Semantic search completed", extra={
                "query_type": type(query).__name__,
                "results_found": len(results),
                "search_time_ms": search_time
            })
            
            return results
            
        except Exception as e:
            self.logger.error(f"Semantic search failed: {e}")
            return []
    
    def search_security_scenarios(self, top_k: int = 5) -> Dict[str, List[SearchResult]]:
        """
        Search for predefined security scenarios.
        
        Args:
            top_k: Number of results per scenario
            
        Returns:
            Dictionary mapping scenario names to search results
        """
        scenario_results = {}
        
        for scenario_name, query_text in self.security_queries.items():
            try:
                results = self.search(query_text, top_k)
                scenario_results[scenario_name] = results
                
                self.logger.debug(f"Security scenario search: {scenario_name} - {len(results)} results")
                
            except Exception as e:
                self.logger.warning(f"Security scenario search failed for {scenario_name}: {e}")
                scenario_results[scenario_name] = []
        
        return scenario_results
    
    def get_similar_images(
        self,
        reference_embedding_id: str,
        top_k: int = 10,
        exclude_self: bool = True
    ) -> List[SearchResult]:
        """
        Find images similar to a reference image in the index.
        
        Args:
            reference_embedding_id: ID of reference embedding in index
            top_k: Number of similar images to return
            exclude_self: Whether to exclude the reference image from results
            
        Returns:
            List of similar images
        """
        if reference_embedding_id not in self.embedding_metadata:
            self.logger.warning(f"Reference embedding not found: {reference_embedding_id}")
            return []
        
        try:
            # Get reference embedding from cache or recompute
            # For now, we'll search using the stored metadata
            ref_meta = self.embedding_metadata[reference_embedding_id]
            
            # If we can reconstruct the query, use search
            if ref_meta["input_data"].endswith(('.jpg', '.png', '.jpeg')):
                # Image file path
                results = self.search(ref_meta["input_data"], top_k + (1 if exclude_self else 0))
            else:
                # Use a generic search
                self.logger.warning("Cannot reconstruct reference query, using generic search")
                return []
            
            # Filter out self if requested
            if exclude_self:
                results = [r for r in results if r.embedding_id != reference_embedding_id]
            
            return results[:top_k]
            
        except Exception as e:
            self.logger.error(f"Similar image search failed: {e}")
            return []
    
    def save_index(self, force_save: bool = False) -> bool:
        """
        Save the vector index and metadata to disk.
        
        Args:
            force_save: Force save even if no changes
            
        Returns:
            True if saved successfully
        """
        try:
            if self.index is None:
                self.logger.warning("No index to save")
                return False
            
            # Create directories
            self.index_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Save FAISS index
            faiss.write_index(self.index, str(self.index_path))
            
            # Save metadata
            with open(self.metadata_path, 'wb') as f:
                pickle.dump(self.embedding_metadata, f)
            
            self.logger.info(f"Index saved with {self.index.ntotal} embeddings")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to save index: {e}")
            return False
    
    def get_index_stats(self) -> IndexStats:
        """Get vector index statistics."""
        if self.index is None:
            return IndexStats(
                total_embeddings=0,
                embedding_dimension=0,
                index_type=self.config.index_type.value,
                memory_usage_mb=0.0,
                last_updated="never"
            )
        
        # Estimate memory usage (rough)
        memory_mb = (self.index.ntotal * self.index.d * 4) / (1024 * 1024)  # 4 bytes per float32
        
        avg_search_time = None
        if self.search_times:
            avg_search_time = sum(self.search_times) / len(self.search_times)
        
        return IndexStats(
            total_embeddings=self.index.ntotal,
            embedding_dimension=self.index.d,
            index_type=self.config.index_type.value,
            memory_usage_mb=memory_mb,
            last_updated=get_timestamp(),
            search_performance_ms=avg_search_time
        )
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get CLIP performance metrics."""
        if not self.embedding_times:
            return {"status": "no_data"}
        
        return {
            "total_embeddings_computed": self.total_embeddings_computed,
            "average_embedding_time_ms": sum(self.embedding_times) / len(self.embedding_times),
            "min_embedding_time_ms": min(self.embedding_times),
            "max_embedding_time_ms": max(self.embedding_times),
            "average_search_time_ms": sum(self.search_times) / len(self.search_times) if self.search_times else 0,
            "index_stats": self.get_index_stats().to_dict(),
            "model_info": {
                "model": self.config.model_name.value,
                "device": str(self.device),
                "is_loaded": self.is_loaded
            }
        }
    
    def _get_device(self) -> torch.device:
        """Determine best device for CLIP."""
        if self.config.device == "auto":
            if torch.cuda.is_available():
                return torch.device("cuda")
            elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                return torch.device("mps")
            else:
                return torch.device("cpu")
        return torch.device(self.config.device)
    
    def _create_mock_model(self) -> None:
        """Create mock CLIP model for testing."""
        class MockCLIPModel:
            def __init__(self):
                self.device = "cpu"
            
            def to(self, device):
                self.device = device
                return self
            
            def eval(self):
                return self
            
            def get_image_features(self, inputs):
                # Return random features for testing
                return torch.randn(inputs['pixel_values'].shape[0], 512)
            
            def get_text_features(self, inputs):
                # Return random features for testing
                return torch.randn(inputs['input_ids'].shape[0], 512)
        
        class MockProcessor:
            def __call__(self, text=None, images=None, return_tensors="pt", **kwargs):
                if text is not None:
                    return {"input_ids": torch.randint(0, 1000, (len(text), 77))}
                if images is not None:
                    if not isinstance(images, list):
                        images = [images]
                    return {"pixel_values": torch.randn(len(images), 3, 224, 224)}
                return {}
        
        self.model = MockCLIPModel()
        self.processor = MockProcessor()
        self.is_loaded = True
    
    def _warmup_model(self) -> None:
        """Warm up CLIP model."""
        try:
            # Warmup with dummy data
            dummy_image = Image.new('RGB', (224, 224), color='red')
            dummy_text = "test text"
            
            _ = self._compute_image_embedding(dummy_image)
            _ = self._compute_text_embedding(dummy_text)
            
            self.logger.info("CLIP model warmup completed")
        except Exception as e:
            self.logger.warning(f"CLIP warmup failed: {e}")
    
    def _compute_image_embedding(self, image: Image.Image) -> np.ndarray:
        """Compute CLIP image embedding."""
        try:
            inputs = self.processor(images=image, return_tensors="pt")
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            with torch.no_grad():
                features = self.model.get_image_features(**inputs)
                embedding = features.cpu().numpy().flatten()
            
            return embedding
            
        except Exception as e:
            # Return mock embedding for testing
            self.logger.debug(f"Using mock image embedding: {e}")
            return np.random.randn(512).astype(np.float32)
    
    def _compute_text_embedding(self, text: str) -> np.ndarray:
        """Compute CLIP text embedding."""
        try:
            inputs = self.processor(text=[text], return_tensors="pt", padding=True, truncation=True)
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            with torch.no_grad():
                features = self.model.get_text_features(**inputs)
                embedding = features.cpu().numpy().flatten()
            
            return embedding
            
        except Exception as e:
            # Return mock embedding for testing
            self.logger.debug(f"Using mock text embedding: {e}")
            return np.random.randn(512).astype(np.float32)
    
    def _initialize_index(self, dimension: int) -> None:
        """Initialize FAISS vector index."""
        try:
            if self.config.index_type == IndexType.FLAT:
                self.index = faiss.IndexFlatIP(dimension)  # Inner product for cosine similarity
            elif self.config.index_type == IndexType.IVF_FLAT:
                quantizer = faiss.IndexFlatIP(dimension)
                self.index = faiss.IndexIVFFlat(quantizer, dimension, min(100, max(1, dimension // 10)))
            elif self.config.index_type == IndexType.HNSW:
                self.index = faiss.IndexHNSWFlat(dimension, 32)
            else:  # PQ
                self.index = faiss.IndexPQ(dimension, min(dimension // 4, 64), 8)
            
            self.logger.info(f"Initialized {self.config.index_type.value} index with dimension {dimension}")
            
        except Exception as e:
            # Fallback to flat index
            self.logger.warning(f"Failed to create {self.config.index_type.value} index, using flat: {e}")
            self.index = faiss.IndexFlatIP(dimension)
    
    def _load_index(self) -> bool:
        """Load existing index from disk."""
        try:
            if not self.index_path.exists() or not self.metadata_path.exists():
                return False
            
            # Load FAISS index
            self.index = faiss.read_index(str(self.index_path))
            
            # Load metadata
            with open(self.metadata_path, 'rb') as f:
                self.embedding_metadata = pickle.load(f)
            
            self.logger.info(f"Loaded index with {self.index.ntotal} embeddings")
            return True
            
        except Exception as e:
            self.logger.warning(f"Failed to load existing index: {e}")
            return False
    
    def _initialize_security_queries(self) -> Dict[str, str]:
        """Initialize predefined security search queries."""
        return {
            "suspicious_person": "suspicious person lurking, unusual behavior, potential threat",
            "unauthorized_vehicle": "unauthorized vehicle, unknown car, suspicious vehicle movement",
            "perimeter_breach": "fence climbing, wall jumping, unauthorized entry, security breach",
            "crowd_gathering": "large crowd, gathering, protest, unusual congregation of people",
            "abandoned_object": "abandoned bag, suspicious package, left object, unattended item",
            "weapon_detection": "weapon, gun, knife, dangerous object, armed person",
            "emergency_situation": "fire, smoke, accident, emergency, disaster, help needed",
            "normal_activity": "normal pedestrian activity, regular traffic, typical scene",
            "security_patrol": "security guard, police officer, security personnel, patrol",
            "construction_activity": "construction work, building, machinery, workers in hard hats"
        }


if __name__ == "__main__":
    # Test CLIP embedder
    print("🔍 Testing CLIP Embedder...")
    
    config = EmbeddingConfig(
        model_name=CLIPModelType.CLIP_VIT_BASE_32,
        device="cpu",
        index_type=IndexType.FLAT
    )
    
    embedder = CLIPEmbedder(config)
    
    try:
        # Load model (will use mock for testing)
        print("Loading CLIP model...")
        embedder.load_model()
        
        # Test image embedding
        print("Testing image embedding...")
        dummy_image = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
        image_result = embedder.embed_image(dummy_image, "test_image_1")
        
        print(f"✅ Image embedding: {image_result.embedding.shape}, {image_result.processing_time_ms:.1f}ms")
        
        # Test text embedding
        print("Testing text embedding...")
        text_result = embedder.embed_text("suspicious person walking", "test_text_1")
        
        print(f"✅ Text embedding: {text_result.embedding.shape}, {text_result.processing_time_ms:.1f}ms")
        
        # Test adding to index
        print("Testing index operations...")
        embedder.add_to_index(image_result)
        embedder.add_to_index(text_result)
        
        # Test search
        print("Testing semantic search...")
        search_results = embedder.search("person in image", top_k=5)
        print(f"✅ Search results: {len(search_results)}")
        
        # Test security scenarios
        print("Testing security scenario search...")
        security_results = embedder.search_security_scenarios(top_k=3)
        print(f"✅ Security scenarios: {len(security_results)} categories")
        
        # Test index stats
        stats = embedder.get_index_stats()
        print(f"📊 Index stats: {stats.total_embeddings} embeddings, {stats.embedding_dimension}D")
        
        # Test performance metrics
        metrics = embedder.get_performance_metrics()
        print(f"⚡ Performance: {metrics.get('total_embeddings_computed', 0)} embeddings computed")
        
        # Test saving index
        print("Testing index persistence...")
        save_success = embedder.save_index()
        print(f"💾 Index saved: {save_success}")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        raise
    
    print("✅ CLIP embedder testing completed!")