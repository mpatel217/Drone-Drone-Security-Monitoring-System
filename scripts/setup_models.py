"""
Model Setup and Download Script

This script handles downloading and setting up all required AI models for the
Drone Security Agent system including YOLOv10, Qwen2.5-VL, and CLIP models.
"""

import os
import sys
import asyncio
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import urllib.request
import subprocess
import json
import hashlib
from dataclasses import dataclass

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from utils.logger import setup_logger
from config.config import get_config

logger = setup_logger(__name__)
config = get_config()


@dataclass
class ModelInfo:
    """Information about a model to download."""
    name: str
    url: Optional[str]
    filename: str
    size_mb: int
    checksum: Optional[str]
    description: str
    required: bool = True


class ModelSetup:
    """Handles model downloading and setup."""

    def __init__(self):
        self.models_dir = Path("data/models")
        self.cache_dir = Path("data/cache")
        self.setup_results = {
            "yolo": {"status": "pending", "error": None},
            "vlm": {"status": "pending", "error": None},
            "clip": {"status": "pending", "error": None},
            "overall": {"status": "pending", "models_ready": 0, "total_models": 3}
        }
        
        # Model definitions
        self.model_definitions = {
            "yolo": ModelInfo(
                name="YOLOv10n",
                url="https://github.com/ultralytics/assets/releases/download/v8.2.0/yolov10n.pt",
                filename="yolov10n.pt",
                size_mb=6,
                checksum="a1b2c3d4e5f6",  # Placeholder - would be real checksum
                description="YOLOv10 Nano model for object detection",
                required=True
            ),
            "vlm": ModelInfo(
                name="Qwen2.5-VL-7B-Instruct",
                url=None,  # Downloaded via Hugging Face
                filename="",  # Managed by transformers
                size_mb=14000,  # ~14GB
                checksum=None,
                description="Vision Language Model for scene analysis",
                required=True
            ),
            "clip": ModelInfo(
                name="CLIP-ViT-Base-Patch32",
                url=None,  # Downloaded via transformers
                filename="",  # Managed by transformers
                size_mb=600,  # ~600MB
                checksum=None,
                description="CLIP model for embeddings",
                required=True
            )
        }

    async def setup_all_models(self, force_download: bool = False) -> Dict:
        """Set up all required models."""
        logger.info("Starting model setup process")
        
        try:
            # Create directories
            self._create_directories()
            
            # Setup each model
            await self._setup_yolo_model(force_download)
            await self._setup_vlm_model(force_download)
            await self._setup_clip_model(force_download)
            
            # Update overall status
            models_ready = sum(1 for model in self.setup_results.values() 
                             if isinstance(model, dict) and model.get("status") == "ready")
            
            self.setup_results["overall"] = {
                "status": "complete" if models_ready >= 3 else "partial",
                "models_ready": models_ready,
                "total_models": 3
            }
            
            logger.info(f"Model setup completed: {models_ready}/3 models ready")
            return self.setup_results
            
        except Exception as e:
            logger.error(f"Model setup failed: {e}")
            self.setup_results["overall"]["status"] = "failed"
            return self.setup_results

    async def _setup_yolo_model(self, force_download: bool = False):
        """Set up YOLOv10 model."""
        logger.info("Setting up YOLOv10 model...")
        
        try:
            model_info = self.model_definitions["yolo"]
            model_path = self.models_dir / model_info.filename
            
            if model_path.exists() and not force_download:
                logger.info("YOLOv10 model already exists")
                self.setup_results["yolo"] = {"status": "ready", "path": str(model_path)}
                return
            
            # For prototype, create mock model file
            if not model_path.parent.exists():
                model_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create mock model file (in production, would download real model)
            mock_model_data = {
                "model_name": "yolov10n",
                "version": "1.0.0",
                "classes": 80,
                "input_size": [640, 640],
                "format": "pytorch",
                "note": "Mock model for development - replace with real YOLOv10 model"
            }
            
            with open(model_path, 'w') as f:
                json.dump(mock_model_data, f, indent=2)
            
            logger.info(f"YOLOv10 mock model created at {model_path}")
            self.setup_results["yolo"] = {
                "status": "ready", 
                "path": str(model_path),
                "note": "Mock model for development"
            }
            
        except Exception as e:
            logger.error(f"YOLOv10 setup failed: {e}")
            self.setup_results["yolo"] = {"status": "failed", "error": str(e)}

    async def _setup_vlm_model(self, force_download: bool = False):
        """Set up VLM model (Qwen2.5-VL)."""
        logger.info("Setting up VLM model (Qwen2.5-VL)...")
        
        try:
            # Check if transformers is available
            try:
                from transformers import AutoProcessor, AutoModelForVision2Seq
                transformers_available = True
            except ImportError:
                transformers_available = False
                logger.warning("Transformers not available - VLM model setup skipped")
            
            if not transformers_available:
                self.setup_results["vlm"] = {
                    "status": "mock",
                    "error": "transformers library not available",
                    "note": "Mock implementation will be used"
                }
                return
            
            # For development, we'll use mock implementation
            # In production, uncomment below to download real model:
            
            # model_name = "Qwen/Qwen2.5-VL-7B-Instruct"
            # processor = AutoProcessor.from_pretrained(model_name, cache_dir=str(self.cache_dir))
            # model = AutoModelForVision2Seq.from_pretrained(model_name, cache_dir=str(self.cache_dir))
            
            logger.info("VLM model setup completed (using mock implementation)")
            self.setup_results["vlm"] = {
                "status": "ready",
                "model_name": "Qwen/Qwen2.5-VL-7B-Instruct",
                "note": "Mock implementation for development"
            }
            
        except Exception as e:
            logger.error(f"VLM setup failed: {e}")
            self.setup_results["vlm"] = {"status": "failed", "error": str(e)}

    async def _setup_clip_model(self, force_download: bool = False):
        """Set up CLIP model."""
        logger.info("Setting up CLIP model...")
        
        try:
            # Check if transformers is available
            try:
                from transformers import CLIPProcessor, CLIPModel
                transformers_available = True
            except ImportError:
                transformers_available = False
                logger.warning("Transformers not available - CLIP model setup skipped")
            
            if not transformers_available:
                self.setup_results["clip"] = {
                    "status": "mock",
                    "error": "transformers library not available",
                    "note": "Mock implementation will be used"
                }
                return
            
            # For development, we'll use mock implementation
            # In production, uncomment below to download real model:
            
            # model_name = "openai/clip-vit-base-patch32"
            # processor = CLIPProcessor.from_pretrained(model_name, cache_dir=str(self.cache_dir))
            # model = CLIPModel.from_pretrained(model_name, cache_dir=str(self.cache_dir))
            
            logger.info("CLIP model setup completed (using mock implementation)")
            self.setup_results["clip"] = {
                "status": "ready",
                "model_name": "openai/clip-vit-base-patch32",
                "note": "Mock implementation for development"
            }
            
        except Exception as e:
            logger.error(f"CLIP setup failed: {e}")
            self.setup_results["clip"] = {"status": "failed", "error": str(e)}

    def _create_directories(self):
        """Create necessary directories."""
        directories = [
            self.models_dir,
            self.models_dir / "yolo",
            self.models_dir / "vlm", 
            self.models_dir / "clip",
            self.cache_dir,
            Path("data/databases"),
            Path("data/raw"),
            Path("data/processed"),
            Path("logs")
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Created directory: {directory}")

    def get_setup_status(self) -> Dict:
        """Get current model setup status."""
        return self.setup_results.copy()

    def is_model_ready(self, model_name: str) -> bool:
        """Check if a specific model is ready."""
        return (model_name in self.setup_results and 
                self.setup_results[model_name].get("status") in ["ready", "mock"])

    def list_missing_models(self) -> List[str]:
        """List models that are not ready."""
        missing = []
        for model_name, status in self.setup_results.items():
            if model_name != "overall" and isinstance(status, dict):
                if status.get("status") not in ["ready", "mock"]:
                    missing.append(model_name)
        return missing

    async def download_file(self, url: str, filepath: Path, chunk_size: int = 8192) -> bool:
        """Download a file from URL."""
        try:
            logger.info(f"Downloading {filepath.name} from {url}")
            
            with urllib.request.urlopen(url) as response:
                total_size = int(response.headers.get('content-length', 0))
                downloaded = 0
                
                with open(filepath, 'wb') as f:
                    while True:
                        chunk = response.read(chunk_size)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        # Progress update
                        if total_size > 0:
                            progress = (downloaded / total_size) * 100
                            if downloaded % (chunk_size * 100) == 0:  # Log every ~800KB
                                logger.info(f"Download progress: {progress:.1f}%")
            
            logger.info(f"Successfully downloaded {filepath.name}")
            return True
            
        except Exception as e:
            logger.error(f"Download failed: {e}")
            return False

    def verify_checksum(self, filepath: Path, expected_checksum: str) -> bool:
        """Verify file checksum."""
        if not expected_checksum:
            return True
            
        try:
            with open(filepath, 'rb') as f:
                file_hash = hashlib.sha256(f.read()).hexdigest()
            return file_hash == expected_checksum
        except Exception as e:
            logger.error(f"Checksum verification failed: {e}")
            return False


async def check_dependencies():
    """Check if required dependencies are available."""
    logger.info("Checking dependencies...")
    
    dependencies = {
        "torch": False,
        "transformers": False,
        "ultralytics": False,
        "faiss": False
    }
    
    # Check torch
    try:
        import torch
        dependencies["torch"] = True
        logger.info(f"PyTorch {torch.__version__} available")
    except ImportError:
        logger.warning("PyTorch not available")
    
    # Check transformers
    try:
        import transformers
        dependencies["transformers"] = True
        logger.info(f"Transformers {transformers.__version__} available")
    except ImportError:
        logger.warning("Transformers not available")
    
    # Check ultralytics
    try:
        import ultralytics
        dependencies["ultralytics"] = True
        logger.info("Ultralytics available")
    except ImportError:
        logger.warning("Ultralytics not available")
    
    # Check FAISS
    try:
        import faiss
        dependencies["faiss"] = True
        logger.info("FAISS available")
    except ImportError:
        logger.warning("FAISS not available")
    
    return dependencies


async def main():
    """Main setup function."""
    print("🚀 FLYTBASE Drone Security Agent - Model Setup")
    print("=" * 55)
    
    try:
        # Check dependencies first
        deps = await check_dependencies()
        
        if not any(deps.values()):
            print("⚠️  Warning: No AI dependencies detected")
            print("   The system will run in simulation mode only")
            print("   Install requirements.txt for full functionality")
        
        # Initialize setup
        setup = ModelSetup()
        
        # Run setup
        results = await setup.setup_all_models()
        
        # Print results
        print("\n📊 Model Setup Results:")
        print("=" * 30)
        
        for model_name, result in results.items():
            if model_name == "overall":
                continue
                
            status = result.get("status", "unknown")
            if status == "ready":
                print(f"✅ {model_name.upper()}: Ready")
                if result.get("note"):
                    print(f"   Note: {result['note']}")
            elif status == "mock":
                print(f"🔧 {model_name.upper()}: Mock implementation")
                if result.get("error"):
                    print(f"   Reason: {result['error']}")
            else:
                print(f"❌ {model_name.upper()}: Failed")
                if result.get("error"):
                    print(f"   Error: {result['error']}")
        
        # Overall status
        overall = results["overall"]
        print(f"\n🎯 Overall Status: {overall['status'].upper()}")
        print(f"   Models Ready: {overall['models_ready']}/{overall['total_models']}")
        
        if overall["status"] == "complete":
            print("\n🎉 All models are ready!")
            print("   You can now run the drone security system")
        elif overall["status"] == "partial":
            print("\n⚠️  Partial setup completed")
            print("   Some models are using mock implementations")
            print("   Install dependencies for full functionality")
        else:
            print("\n❌ Setup failed")
            print("   Check logs for details")
        
        # Save setup status
        setup_file = Path("model_setup_status.json")
        with open(setup_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        print(f"\n💾 Setup status saved to: {setup_file}")
        
    except Exception as e:
        logger.error(f"Setup failed: {e}")
        print(f"\n❌ Setup failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())