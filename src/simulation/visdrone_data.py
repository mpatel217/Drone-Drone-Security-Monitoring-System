#!/usr/bin/env python3
"""
VisDrone dataset-compatible data generator for Drone Security Agent.

This module generates realistic object detection data in VisDrone format,
providing consistent test data for YOLO model training and validation.

VisDrone Dataset Categories:
- 0: ignored regions
- 1: pedestrian
- 2: people
- 3: bicycle
- 4: car
- 5: van
- 6: truck
- 7: tricycle
- 8: awning-tricycle
- 9: bus
- 10: motor
- 11: others
"""

import random
import json
import numpy as np
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass, asdict
from pathlib import Path
from datetime import datetime, timedelta
from enum import Enum

from ..config.constants import VISDRONE_CLASSES
from ..utils.helpers import get_timestamp
from ..utils.validators import validate_bbox
from ..utils.exceptions import ValidationError, DataGenerationError


class VisdroneDifficulty(Enum):
    """Object detection difficulty levels."""
    EASY = 0
    MODERATE = 1
    HARD = 2


class VisdroneVisibility(Enum):
    """Object visibility levels."""
    FULLY_VISIBLE = 0
    PARTIALLY_OCCLUDED = 1
    LARGELY_OCCLUDED = 2


@dataclass
class VisdroneAnnotation:
    """Single object annotation in VisDrone format."""
    bbox_left: int
    bbox_top: int
    bbox_width: int
    bbox_height: int
    score: float
    object_category: int
    truncation: int  # 0=no, 1=partial, 2=heavy
    occlusion: int   # 0=no, 1=partial, 2=heavy
    
    def to_yolo_format(self, image_width: int, image_height: int) -> str:
        """Convert to YOLO format string."""
        center_x = (self.bbox_left + self.bbox_width / 2) / image_width
        center_y = (self.bbox_top + self.bbox_height / 2) / image_height
        width = self.bbox_width / image_width
        height = self.bbox_height / image_height
        
        return f"{self.object_category} {center_x:.6f} {center_y:.6f} {width:.6f} {height:.6f}"
    
    def to_coco_format(self, annotation_id: int, image_id: int) -> Dict[str, Any]:
        """Convert to COCO format dictionary."""
        return {
            "id": annotation_id,
            "image_id": image_id,
            "category_id": self.object_category,
            "bbox": [self.bbox_left, self.bbox_top, self.bbox_width, self.bbox_height],
            "area": self.bbox_width * self.bbox_height,
            "iscrowd": 0,
            "score": self.score,
            "truncation": self.truncation,
            "occlusion": self.occlusion
        }


@dataclass
class VisdroneImage:
    """Image metadata and annotations."""
    image_id: int
    filename: str
    width: int
    height: int
    timestamp: str
    location: Tuple[float, float]  # (latitude, longitude)
    altitude: float
    camera_angle: float
    weather: str
    time_of_day: str
    annotations: List[VisdroneAnnotation]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format."""
        return {
            "image_id": self.image_id,
            "filename": self.filename,
            "width": self.width,
            "height": self.height,
            "timestamp": self.timestamp,
            "location": self.location,
            "altitude": self.altitude,
            "camera_angle": self.camera_angle,
            "weather": self.weather,
            "time_of_day": self.time_of_day,
            "num_annotations": len(self.annotations),
            "annotations": [asdict(ann) for ann in self.annotations]
        }


VISDRONE_SCENARIOS = {
    "urban_traffic": {
        "description": "Urban intersection with mixed traffic",
        "common_objects": [3, 4, 5, 10, 1, 2],  # cars, bikes, people, motors
        "density": "high",
        "typical_counts": {"car": (5, 15), "pedestrian": (3, 8), "bicycle": (1, 4), "motor": (1, 3)}
    },
    "parking_lot": {
        "description": "Commercial parking area with vehicles and people",
        "common_objects": [4, 5, 6, 1, 2],  # cars, vans, trucks, people
        "density": "medium",
        "typical_counts": {"car": (8, 20), "pedestrian": (2, 6), "van": (1, 3), "truck": (0, 2)}
    },
    "highway": {
        "description": "Highway with fast-moving vehicles",
        "common_objects": [4, 5, 6, 9],  # cars, vans, trucks, buses
        "density": "medium",
        "typical_counts": {"car": (10, 25), "van": (2, 5), "truck": (1, 4), "bus": (0, 2)}
    },
    "residential": {
        "description": "Residential area with light traffic",
        "common_objects": [1, 2, 3, 4, 10],  # people, bikes, cars, motors
        "density": "low",
        "typical_counts": {"pedestrian": (2, 5), "car": (3, 8), "bicycle": (1, 3), "motor": (0, 2)}
    },
    "construction": {
        "description": "Construction site with specialized vehicles",
        "common_objects": [6, 1, 2, 11],  # trucks, workers, equipment
        "density": "medium", 
        "typical_counts": {"truck": (3, 7), "pedestrian": (5, 10), "others": (2, 5)}
    },
    "school_zone": {
        "description": "School area with pedestrians and vehicles",
        "common_objects": [1, 2, 3, 4, 9],  # students, bikes, cars, buses
        "density": "high",
        "typical_counts": {"pedestrian": (10, 25), "bicycle": (3, 8), "car": (5, 12), "bus": (1, 3)}
    },
    "market_area": {
        "description": "Busy market with crowds and mixed traffic",
        "common_objects": [1, 2, 7, 8, 10],  # people, tricycles, motors
        "density": "very_high",
        "typical_counts": {"pedestrian": (15, 30), "people": (5, 12), "tricycle": (2, 6), "motor": (3, 7)}
    },
    "industrial": {
        "description": "Industrial zone with trucks and machinery",
        "common_objects": [6, 5, 1, 11],  # trucks, vans, workers, equipment
        "density": "low",
        "typical_counts": {"truck": (5, 12), "van": (2, 5), "pedestrian": (3, 8), "others": (1, 4)}
    }
}


class VisdroneDataGenerator:
    """Generate VisDrone-compatible dataset for training and testing."""
    
    def __init__(self, image_width: int = 1920, image_height: int = 1080):
        """
        Initialize the VisDrone data generator.
        
        Args:
            image_width: Generated image width
            image_height: Generated image height
        """
        self.image_width = image_width
        self.image_height = image_height
        self.image_counter = 0
        self.annotation_counter = 0
        
        # Load class information
        self.class_names = VISDRONE_CLASSES
        self.num_classes = len(self.class_names)
        
        # Define typical object sizes (width, height) in pixels
        self.typical_sizes = {
            1: (20, 50),    # pedestrian
            2: (25, 55),    # people
            3: (30, 20),    # bicycle  
            4: (80, 35),    # car
            5: (100, 40),   # van
            6: (120, 50),   # truck
            7: (40, 25),    # tricycle
            8: (45, 30),    # awning-tricycle
            9: (150, 60),   # bus
            10: (35, 20),   # motor
            11: (50, 40)    # others
        }
        
        # Define weather conditions and times
        self.weather_conditions = ["clear", "cloudy", "overcast", "light_rain", "foggy"]
        self.times_of_day = ["morning", "afternoon", "evening", "night"]
        
    def generate_annotation(
        self, 
        object_category: int, 
        scenario_context: Dict[str, Any],
        avoid_regions: List[Tuple[int, int, int, int]] = None
    ) -> VisdroneAnnotation:
        """
        Generate a single object annotation.
        
        Args:
            object_category: Object class ID (1-11)
            scenario_context: Context about the scenario
            avoid_regions: List of (x, y, w, h) regions to avoid
            
        Returns:
            Generated annotation
        """
        if avoid_regions is None:
            avoid_regions = []
            
        # Get base object size with variation
        if object_category in self.typical_sizes:
            base_width, base_height = self.typical_sizes[object_category]
        else:
            base_width, base_height = 50, 40
            
        # Apply size variation (±30%)
        size_variation = random.uniform(0.7, 1.3)
        width = int(base_width * size_variation)
        height = int(base_height * size_variation)
        
        # Ensure minimum size
        width = max(width, 10)
        height = max(height, 10)
        
        # Generate position avoiding overlaps
        max_attempts = 50
        for _ in range(max_attempts):
            x = random.randint(0, max(0, self.image_width - width))
            y = random.randint(0, max(0, self.image_height - height))
            
            # Check for overlaps with existing regions
            overlaps = False
            current_bbox = (x, y, width, height)
            
            for avoid_x, avoid_y, avoid_w, avoid_h in avoid_regions:
                if self._bboxes_overlap(current_bbox, (avoid_x, avoid_y, avoid_w, avoid_h)):
                    overlaps = True
                    break
                    
            if not overlaps:
                break
        else:
            # If we couldn't find a non-overlapping position, use random
            x = random.randint(0, max(0, self.image_width - width))
            y = random.randint(0, max(0, self.image_height - height))
            
        # Generate occlusion and truncation based on position and scenario
        truncation = self._calculate_truncation(x, y, width, height)
        occlusion = self._calculate_occlusion(scenario_context.get("density", "medium"))
        
        # Generate confidence score
        base_score = random.uniform(0.7, 0.99)
        # Reduce score for occluded/truncated objects
        if occlusion > 0:
            base_score *= random.uniform(0.8, 0.95)
        if truncation > 0:
            base_score *= random.uniform(0.85, 0.95)
            
        return VisdroneAnnotation(
            bbox_left=x,
            bbox_top=y,
            bbox_width=width,
            bbox_height=height,
            score=base_score,
            object_category=object_category,
            truncation=truncation,
            occlusion=occlusion
        )
    
    def generate_image(
        self, 
        scenario_name: str = "urban_traffic",
        location: Tuple[float, float] = None,
        timestamp: str = None
    ) -> VisdroneImage:
        """
        Generate a complete image with annotations.
        
        Args:
            scenario_name: Type of scenario to generate
            location: GPS coordinates (lat, lon)
            timestamp: ISO timestamp string
            
        Returns:
            Generated image data
        """
        self.image_counter += 1
        
        if scenario_name not in VISDRONE_SCENARIOS:
            raise ValidationError(f"Unknown scenario: {scenario_name}")
            
        scenario = VISDRONE_SCENARIOS[scenario_name]
        
        # Set defaults
        if location is None:
            # Generate random location (rough San Francisco area for realism)
            location = (
                37.7749 + random.uniform(-0.1, 0.1),
                -122.4194 + random.uniform(-0.1, 0.1)
            )
            
        if timestamp is None:
            timestamp = get_timestamp()
            
        # Generate image metadata
        filename = f"IMG_{self.image_counter:06d}.jpg"
        altitude = random.uniform(50, 150)  # meters
        camera_angle = random.uniform(-15, 15)  # degrees
        weather = random.choice(self.weather_conditions)
        time_of_day = random.choice(self.times_of_day)
        
        # Generate annotations based on scenario
        annotations = []
        avoid_regions = []
        
        for obj_class, (min_count, max_count) in scenario["typical_counts"].items():
            # Map object name to class ID
            class_id = self._get_class_id(obj_class)
            if class_id is None:
                continue
                
            # Determine how many objects of this type
            num_objects = random.randint(min_count, max_count)
            
            # Apply density multiplier
            density_multipliers = {
                "low": 0.7, "medium": 1.0, "high": 1.3, "very_high": 1.6
            }
            density_mult = density_multipliers.get(scenario.get("density", "medium"), 1.0)
            num_objects = int(num_objects * density_mult)
            
            # Generate annotations for this object type
            for _ in range(num_objects):
                try:
                    annotation = self.generate_annotation(class_id, scenario, avoid_regions)
                    annotations.append(annotation)
                    
                    # Add to avoid regions for next objects
                    avoid_regions.append((
                        annotation.bbox_left,
                        annotation.bbox_top,
                        annotation.bbox_width,
                        annotation.bbox_height
                    ))
                    
                except Exception as e:
                    # Skip this annotation if generation fails
                    continue
        
        return VisdroneImage(
            image_id=self.image_counter,
            filename=filename,
            width=self.image_width,
            height=self.image_height,
            timestamp=timestamp,
            location=location,
            altitude=altitude,
            camera_angle=camera_angle,
            weather=weather,
            time_of_day=time_of_day,
            annotations=annotations
        )
    
    def generate_dataset(
        self,
        num_images: int,
        scenario_distribution: Dict[str, float] = None,
        output_dir: Path = None
    ) -> List[VisdroneImage]:
        """
        Generate a complete dataset with multiple images.
        
        Args:
            num_images: Number of images to generate
            scenario_distribution: Distribution of scenarios (name -> probability)
            output_dir: Directory to save annotations (optional)
            
        Returns:
            List of generated images
        """
        if scenario_distribution is None:
            # Default balanced distribution
            scenarios = list(VISDRONE_SCENARIOS.keys())
            scenario_distribution = {name: 1.0/len(scenarios) for name in scenarios}
        
        # Normalize distribution
        total_prob = sum(scenario_distribution.values())
        scenario_distribution = {k: v/total_prob for k, v in scenario_distribution.items()}
        
        # Generate images
        dataset = []
        scenario_names = list(scenario_distribution.keys())
        scenario_probs = list(scenario_distribution.values())
        
        for i in range(num_images):
            # Select scenario based on distribution
            scenario_name = np.random.choice(scenario_names, p=scenario_probs)
            
            # Generate image
            image = self.generate_image(scenario_name)
            dataset.append(image)
            
            # Save annotations if output directory specified
            if output_dir:
                self._save_annotations(image, output_dir)
        
        return dataset
    
    def _get_class_id(self, class_name: str) -> Optional[int]:
        """Map class name to VisDrone class ID."""
        name_mapping = {
            "pedestrian": 1, "people": 2, "bicycle": 3, "car": 4, "van": 5,
            "truck": 6, "tricycle": 7, "awning-tricycle": 8, "bus": 9,
            "motor": 10, "others": 11
        }
        return name_mapping.get(class_name)
    
    def _bboxes_overlap(self, bbox1: Tuple[int, int, int, int], bbox2: Tuple[int, int, int, int]) -> bool:
        """Check if two bounding boxes overlap."""
        x1, y1, w1, h1 = bbox1
        x2, y2, w2, h2 = bbox2
        
        return not (x1 + w1 <= x2 or x2 + w2 <= x1 or y1 + h1 <= y2 or y2 + h2 <= y1)
    
    def _calculate_truncation(self, x: int, y: int, width: int, height: int) -> int:
        """Calculate truncation level based on position."""
        # Check if object is near image boundaries
        border_threshold = 10
        
        if (x <= border_threshold or y <= border_threshold or 
            x + width >= self.image_width - border_threshold or 
            y + height >= self.image_height - border_threshold):
            return random.choice([1, 2])  # Partial or heavy truncation
        return 0  # No truncation
    
    def _calculate_occlusion(self, density: str) -> int:
        """Calculate occlusion level based on scene density."""
        occlusion_probs = {
            "low": [0.8, 0.15, 0.05],      # mostly visible
            "medium": [0.6, 0.25, 0.15],   # some occlusion
            "high": [0.4, 0.35, 0.25],     # frequent occlusion
            "very_high": [0.3, 0.4, 0.3]   # heavy occlusion
        }
        
        probs = occlusion_probs.get(density, occlusion_probs["medium"])
        return np.random.choice([0, 1, 2], p=probs)
    
    def _save_annotations(self, image: VisdroneImage, output_dir: Path) -> None:
        """Save image annotations to files."""
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Save in VisDrone format
        visdrone_file = output_dir / f"{image.filename.replace('.jpg', '.txt')}"
        with open(visdrone_file, 'w') as f:
            for ann in image.annotations:
                f.write(f"{ann.bbox_left},{ann.bbox_top},{ann.bbox_width},{ann.bbox_height},"
                       f"{ann.score:.3f},{ann.object_category},{ann.truncation},{ann.occlusion}\n")
        
        # Save in YOLO format
        yolo_file = output_dir / f"yolo_{image.filename.replace('.jpg', '.txt')}"
        with open(yolo_file, 'w') as f:
            for ann in image.annotations:
                f.write(ann.to_yolo_format(image.width, image.height) + '\n')
        
        # Save metadata
        metadata_file = output_dir / f"meta_{image.filename.replace('.jpg', '.json')}"
        with open(metadata_file, 'w') as f:
            json.dump(image.to_dict(), f, indent=2)


def generate_sample_dataset(num_images: int = 100, output_dir: str = None) -> List[VisdroneImage]:
    """
    Generate a sample VisDrone dataset for testing.
    
    Args:
        num_images: Number of images to generate
        output_dir: Directory to save files (optional)
        
    Returns:
        Generated dataset
    """
    generator = VisdroneDataGenerator()
    
    # Create realistic scenario distribution
    scenario_distribution = {
        "urban_traffic": 0.25,
        "parking_lot": 0.15,
        "residential": 0.20,
        "highway": 0.10,
        "school_zone": 0.10,
        "market_area": 0.08,
        "construction": 0.07,
        "industrial": 0.05
    }
    
    output_path = Path(output_dir) if output_dir else None
    return generator.generate_dataset(num_images, scenario_distribution, output_path)


if __name__ == "__main__":
    # Generate sample dataset for testing
    print("🎯 Generating VisDrone-compatible dataset...")
    
    try:
        dataset = generate_sample_dataset(20, "data/visdrone_samples")
        print(f"✅ Generated {len(dataset)} images successfully")
        
        # Print statistics
        total_annotations = sum(len(img.annotations) for img in dataset)
        print(f"📊 Total annotations: {total_annotations}")
        print(f"📊 Average annotations per image: {total_annotations/len(dataset):.1f}")
        
        # Show scenario distribution
        scenarios = {}
        for img in dataset:
            # Infer scenario from annotation patterns (simplified)
            num_cars = sum(1 for ann in img.annotations if ann.object_category == 4)
            num_people = sum(1 for ann in img.annotations if ann.object_category in [1, 2])
            
            if num_people > 10:
                scenario = "high_pedestrian"
            elif num_cars > 10:
                scenario = "high_traffic"
            else:
                scenario = "mixed"
                
            scenarios[scenario] = scenarios.get(scenario, 0) + 1
        
        print("📊 Generated scenario distribution:")
        for scenario, count in scenarios.items():
            print(f"   {scenario}: {count}")
            
    except Exception as e:
        print(f"❌ Error generating dataset: {e}")
        raise