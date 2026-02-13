"""
Frame description simulator for drone security scenarios.

This module generates realistic frame descriptions and object detections
matching VisDrone dataset patterns for security monitoring applications.
"""

import random
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum

from ..config.constants import VISDRONE_CLASSES, SECURITY_ZONES
from ..utils.helpers import get_timestamp
from ..utils.validators import validate_frame_data, validate_confidence_score
from ..utils.exceptions import ValidationError

logger = logging.getLogger(__name__)


class SecurityScenario(Enum):
    """Security scenarios for frame generation."""
    NORMAL_ACTIVITY = "normal_activity"
    SUSPICIOUS_PERSON = "suspicious_person"
    UNAUTHORIZED_VEHICLE = "unauthorized_vehicle" 
    PERIMETER_BREACH = "perimeter_breach"
    LOITERING = "loitering"
    CROWD_GATHERING = "crowd_gathering"
    EQUIPMENT_LEFT_BEHIND = "equipment_left_behind"
    AFTER_HOURS_ACTIVITY = "after_hours_activity"
    EMERGENCY_SITUATION = "emergency_situation"
    MAINTENANCE_WORK = "maintenance_work"


class TimeOfDay(Enum):
    """Time of day categories affecting visibility and activity."""
    DAWN = "dawn"           # 5:00-7:00
    MORNING = "morning"     # 7:00-12:00  
    AFTERNOON = "afternoon" # 12:00-17:00
    EVENING = "evening"     # 17:00-20:00
    NIGHT = "night"         # 20:00-5:00


@dataclass
class Detection:
    """
    Object detection result in VisDrone format.
    
    Attributes:
        class_name: Object class (from VisDrone classes)
        confidence: Detection confidence (0.0-1.0)
        bbox: Bounding box [x1, y1, x2, y2] in pixels
        class_id: Numeric class ID from VisDrone
        truncated: Whether object is truncated at image boundary
        occluded: Whether object is partially occluded
        attributes: Additional object attributes
    """
    class_name: str
    confidence: float
    bbox: List[int]
    class_id: int = 0
    truncated: bool = False
    occluded: bool = False
    attributes: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        """Validate detection data after initialization."""
        if self.class_name not in VISDRONE_CLASSES:
            raise ValidationError(f"Invalid class name: {self.class_name}")
        
        validate_confidence_score(self.confidence)
        
        if len(self.bbox) != 4:
            raise ValidationError("Bounding box must have 4 coordinates")
        
        if self.attributes is None:
            self.attributes = {}


@dataclass
class FrameData:
    """
    Complete frame data with metadata and detections.
    
    Attributes:
        frame_id: Unique frame identifier
        timestamp: Frame timestamp in ISO format
        description: Human-readable frame description
        location: Location information
        detections: List of object detections
        scenario: Security scenario type
        time_of_day: Time of day category
        weather_condition: Weather conditions
        visibility: Visibility level
        frame_quality: Image quality score
        analysis_notes: Additional analysis notes
    """
    frame_id: int
    timestamp: str
    description: str
    location: Dict[str, Any]
    detections: List[Detection]
    scenario: str = SecurityScenario.NORMAL_ACTIVITY.value
    time_of_day: str = TimeOfDay.AFTERNOON.value
    weather_condition: str = "clear"
    visibility: str = "high"
    frame_quality: float = 1.0
    analysis_notes: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert frame data to dictionary format."""
        return {
            "frame_id": self.frame_id,
            "timestamp": self.timestamp,
            "description": self.description,
            "location": self.location,
            "detections": [asdict(detection) for detection in self.detections],
            "scenario": self.scenario,
            "time_of_day": self.time_of_day,
            "weather_condition": self.weather_condition,
            "visibility": self.visibility,
            "frame_quality": self.frame_quality,
            "analysis_notes": self.analysis_notes
        }


class FrameSimulator:
    """
    Advanced frame data simulator for security scenarios.
    
    This simulator generates realistic frame descriptions, object detections,
    and security scenarios matching VisDrone dataset patterns.
    """
    
    def __init__(
        self,
        image_width: int = 1920,
        image_height: int = 1080,
        min_objects: int = 1,
        max_objects: int = 8,
        security_zones: Optional[List[str]] = None
    ):
        """
        Initialize frame simulator.
        
        Args:
            image_width: Frame width in pixels
            image_height: Frame height in pixels
            min_objects: Minimum objects per frame
            max_objects: Maximum objects per frame
            security_zones: Available security zones
        """
        self.image_width = image_width
        self.image_height = image_height
        self.min_objects = min_objects
        self.max_objects = max_objects
        self.security_zones = security_zones or SECURITY_ZONES.copy()
        
        # Object frequency weights (realistic distribution)
        self.object_weights = {
            "person": 0.3,
            "people": 0.1,
            "car": 0.25,
            "van": 0.1,
            "truck": 0.08,
            "bicycle": 0.05,
            "bus": 0.03,
            "motor": 0.04,
            "tricycle": 0.02,
            "awning-tricycle": 0.02,
            "pedestrian": 0.01
        }
        
        logger.info(f"Frame simulator initialized: {image_width}x{image_height}, {len(self.security_zones)} zones")
    
    def generate_frame(
        self,
        frame_id: int,
        scenario: Optional[SecurityScenario] = None,
        location_zone: Optional[str] = None,
        time_of_day: Optional[TimeOfDay] = None,
        timestamp: Optional[datetime] = None
    ) -> FrameData:
        """
        Generate single frame with detections and metadata.
        
        Args:
            frame_id: Unique frame identifier
            scenario: Security scenario to generate
            location_zone: Specific security zone
            time_of_day: Time of day for the frame
            timestamp: Frame timestamp
            
        Returns:
            FrameData: Complete frame data
            
        Example:
            >>> sim = FrameSimulator()
            >>> frame = sim.generate_frame(1, SecurityScenario.SUSPICIOUS_PERSON)
            >>> len(frame.detections) > 0
            True
        """
        if timestamp is None:
            timestamp = datetime.utcnow()
        
        if scenario is None:
            scenario = self._select_random_scenario()
        
        if time_of_day is None:
            time_of_day = self._get_time_of_day(timestamp)
        
        if location_zone is None:
            location_zone = random.choice(self.security_zones)
        
        logger.debug(f"Generating frame {frame_id}: {scenario.value} at {location_zone}")
        
        # Generate detections based on scenario
        detections = self._generate_detections(scenario, time_of_day, location_zone)
        
        # Generate location data
        location = self._generate_location_data(location_zone)
        
        # Generate description
        description = self._generate_frame_description(detections, location_zone, scenario, time_of_day)
        
        # Generate weather and visibility
        weather = self._generate_weather_condition(timestamp)
        visibility = self._get_visibility_level(weather, time_of_day)
        
        # Calculate frame quality
        frame_quality = self._calculate_frame_quality(weather, visibility, time_of_day)
        
        # Generate analysis notes
        analysis_notes = self._generate_analysis_notes(scenario, detections, time_of_day)
        
        frame_data = FrameData(
            frame_id=frame_id,
            timestamp=timestamp.isoformat() + 'Z',
            description=description,
            location=location,
            detections=detections,
            scenario=scenario.value,
            time_of_day=time_of_day.value,
            weather_condition=weather,
            visibility=visibility,
            frame_quality=frame_quality,
            analysis_notes=analysis_notes
        )
        
        # Validate generated frame data
        frame_dict = frame_data.to_dict()
        validate_frame_data(frame_dict)
        
        return frame_data
    
    def generate_frame_sequence(
        self,
        start_frame_id: int,
        count: int,
        scenario: Optional[SecurityScenario] = None,
        start_time: Optional[datetime] = None,
        time_interval_seconds: int = 30
    ) -> List[FrameData]:
        """
        Generate sequence of related frames.
        
        Args:
            start_frame_id: Starting frame ID
            count: Number of frames to generate
            scenario: Consistent scenario across frames
            start_time: Starting timestamp
            time_interval_seconds: Time interval between frames
            
        Returns:
            List[FrameData]: Sequence of frame data
        """
        if start_time is None:
            start_time = datetime.utcnow()
        
        frames = []
        current_scenario = scenario
        
        for i in range(count):
            frame_id = start_frame_id + i
            timestamp = start_time + timedelta(seconds=i * time_interval_seconds)
            
            # Occasionally change scenario for variety
            if scenario is None and random.random() < 0.2:
                current_scenario = self._select_random_scenario()
            elif scenario is None and i == 0:
                current_scenario = self._select_random_scenario()
            
            frame = self.generate_frame(
                frame_id=frame_id,
                scenario=current_scenario,
                timestamp=timestamp
            )
            
            frames.append(frame)
        
        logger.info(f"Generated frame sequence: {count} frames from ID {start_frame_id}")
        return frames
    
    def generate_security_incident_sequence(
        self,
        start_frame_id: int,
        incident_type: SecurityScenario,
        duration_minutes: int = 5
    ) -> List[FrameData]:
        """
        Generate sequence showing security incident development.
        
        Args:
            start_frame_id: Starting frame ID
            incident_type: Type of security incident
            duration_minutes: Incident duration in minutes
            
        Returns:
            List[FrameData]: Incident sequence frames
        """
        frames = []
        frame_count = duration_minutes * 2  # 30-second intervals
        start_time = datetime.utcnow()
        
        # Incident progression phases
        phases = ["approach", "incident", "escalation", "resolution"]
        frames_per_phase = frame_count // len(phases)
        
        for phase_idx, phase in enumerate(phases):
            phase_start = phase_idx * frames_per_phase
            phase_end = min((phase_idx + 1) * frames_per_phase, frame_count)
            
            for i in range(phase_start, phase_end):
                frame_id = start_frame_id + i
                timestamp = start_time + timedelta(seconds=i * 30)
                
                # Modify scenario based on phase
                phase_scenario = self._get_incident_scenario_for_phase(incident_type, phase)
                
                frame = self.generate_frame(
                    frame_id=frame_id,
                    scenario=phase_scenario,
                    timestamp=timestamp
                )
                
                # Add phase context to analysis notes
                frame.analysis_notes = f"Incident phase: {phase}. {frame.analysis_notes or ''}"
                
                frames.append(frame)
        
        logger.info(f"Generated security incident sequence: {incident_type.value}, {len(frames)} frames")
        return frames
    
    def _select_random_scenario(self) -> SecurityScenario:
        """Select random security scenario with weighted probabilities."""
        scenario_weights = {
            SecurityScenario.NORMAL_ACTIVITY: 0.4,
            SecurityScenario.SUSPICIOUS_PERSON: 0.15,
            SecurityScenario.UNAUTHORIZED_VEHICLE: 0.12,
            SecurityScenario.AFTER_HOURS_ACTIVITY: 0.1,
            SecurityScenario.LOITERING: 0.08,
            SecurityScenario.PERIMETER_BREACH: 0.06,
            SecurityScenario.CROWD_GATHERING: 0.04,
            SecurityScenario.EQUIPMENT_LEFT_BEHIND: 0.03,
            SecurityScenario.MAINTENANCE_WORK: 0.02,
            SecurityScenario.EMERGENCY_SITUATION: 0.01
        }
        
        scenarios = list(scenario_weights.keys())
        weights = list(scenario_weights.values())
        
        return random.choices(scenarios, weights=weights)[0]
    
    def _generate_detections(
        self,
        scenario: SecurityScenario,
        time_of_day: TimeOfDay,
        location_zone: str
    ) -> List[Detection]:
        """Generate object detections based on scenario."""
        detections = []
        
        # Determine number of objects based on scenario
        if scenario == SecurityScenario.CROWD_GATHERING:
            num_objects = random.randint(5, 12)
        elif scenario == SecurityScenario.NORMAL_ACTIVITY:
            num_objects = random.randint(self.min_objects, self.max_objects)
        else:
            num_objects = random.randint(1, 5)
        
        # Generate primary objects based on scenario
        primary_objects = self._get_scenario_objects(scenario, location_zone)
        
        for obj_class in primary_objects:
            if len(detections) < num_objects:
                detection = self._create_detection(obj_class, scenario, time_of_day)
                detections.append(detection)
        
        # Fill remaining slots with random objects
        while len(detections) < num_objects:
            obj_class = self._select_weighted_object_class()
            detection = self._create_detection(obj_class, scenario, time_of_day)
            detections.append(detection)
        
        return detections
    
    def _get_scenario_objects(self, scenario: SecurityScenario, location_zone: str) -> List[str]:
        """Get primary objects for specific scenarios."""
        if scenario == SecurityScenario.SUSPICIOUS_PERSON:
            return ["person", "person"]
        elif scenario == SecurityScenario.UNAUTHORIZED_VEHICLE:
            return ["car", "truck", "van"][random.randint(0, 2):random.randint(1, 3)]
        elif scenario == SecurityScenario.PERIMETER_BREACH:
            return ["person"]
        elif scenario == SecurityScenario.CROWD_GATHERING:
            return ["person", "people", "person", "person"]
        elif scenario == SecurityScenario.MAINTENANCE_WORK:
            return ["person", "van", "truck"]
        elif location_zone == "parking":
            return ["car", "car", "van"]
        elif location_zone == "gate":
            return ["car", "truck"]
        else:
            return []
    
    def _create_detection(
        self,
        obj_class: str,
        scenario: SecurityScenario,
        time_of_day: TimeOfDay
    ) -> Detection:
        """Create single object detection."""
        # Generate realistic bounding box
        bbox = self._generate_bounding_box(obj_class)
        
        # Generate confidence based on conditions
        confidence = self._generate_confidence(obj_class, scenario, time_of_day)
        
        # Set class ID
        class_id = VISDRONE_CLASSES.index(obj_class) if obj_class in VISDRONE_CLASSES else 0
        
        # Generate occlusion and truncation
        truncated = random.random() < 0.1  # 10% chance
        occluded = random.random() < 0.15   # 15% chance
        
        # Generate attributes
        attributes = self._generate_object_attributes(obj_class, scenario)
        
        return Detection(
            class_name=obj_class,
            confidence=confidence,
            bbox=bbox,
            class_id=class_id,
            truncated=truncated,
            occluded=occluded,
            attributes=attributes
        )
    
    def _generate_bounding_box(self, obj_class: str) -> List[int]:
        """Generate realistic bounding box coordinates."""
        # Object size ranges based on class
        size_ranges = {
            "person": (30, 150),
            "people": (100, 300),
            "car": (80, 250),
            "van": (100, 300),
            "truck": (120, 400),
            "bicycle": (30, 100),
            "bus": (150, 500),
            "motor": (40, 120)
        }
        
        min_size, max_size = size_ranges.get(obj_class, (50, 200))
        
        # Random size within range
        width = random.randint(min_size, max_size)
        height = random.randint(min_size, max_size)
        
        # Random position ensuring bbox is within image
        x1 = random.randint(0, max(1, self.image_width - width))
        y1 = random.randint(0, max(1, self.image_height - height))
        x2 = x1 + width
        y2 = y1 + height
        
        return [x1, y1, x2, y2]
    
    def _generate_confidence(
        self,
        obj_class: str,
        scenario: SecurityScenario, 
        time_of_day: TimeOfDay
    ) -> float:
        """Generate realistic detection confidence."""
        # Base confidence by object class
        base_confidence = {
            "car": 0.85,
            "person": 0.80,
            "truck": 0.88,
            "van": 0.82,
            "bicycle": 0.75,
            "bus": 0.90,
            "people": 0.70,  # Groups are harder to detect
            "motor": 0.78
        }.get(obj_class, 0.75)
        
        # Time of day affects confidence
        if time_of_day == TimeOfDay.NIGHT:
            base_confidence *= 0.7
        elif time_of_day in [TimeOfDay.DAWN, TimeOfDay.EVENING]:
            base_confidence *= 0.85
        
        # Add random variation
        confidence = base_confidence + random.uniform(-0.15, 0.1)
        
        return max(0.3, min(0.99, confidence))
    
    def _generate_object_attributes(
        self,
        obj_class: str,
        scenario: SecurityScenario
    ) -> Dict[str, Any]:
        """Generate additional object attributes."""
        attributes = {}
        
        if obj_class in ["person", "people"]:
            attributes.update({
                "activity": self._get_person_activity(scenario),
                "clothing_color": random.choice(["dark", "light", "bright", "mixed"]),
                "carrying_object": random.random() < 0.2
            })
        elif obj_class in ["car", "van", "truck", "bus"]:
            attributes.update({
                "color": random.choice(["white", "black", "blue", "red", "gray", "silver"]),
                "moving": random.random() < 0.7,
                "license_visible": random.random() < 0.6
            })
        elif obj_class in ["bicycle", "motor"]:
            attributes.update({
                "rider_present": random.random() < 0.8,
                "moving": random.random() < 0.5
            })
        
        return attributes
    
    def _get_person_activity(self, scenario: SecurityScenario) -> str:
        """Get person activity based on scenario."""
        if scenario == SecurityScenario.SUSPICIOUS_PERSON:
            return random.choice(["loitering", "looking_around", "hiding", "approaching"])
        elif scenario == SecurityScenario.NORMAL_ACTIVITY:
            return random.choice(["walking", "standing", "working", "talking"])
        elif scenario == SecurityScenario.MAINTENANCE_WORK:
            return random.choice(["working", "carrying_tools", "inspecting"])
        else:
            return random.choice(["walking", "standing", "running", "sitting"])
    
    def _select_weighted_object_class(self) -> str:
        """Select object class based on frequency weights."""
        classes = list(self.object_weights.keys())
        weights = list(self.object_weights.values())
        
        return random.choices(classes, weights=weights)[0]
    
    def _generate_location_data(self, location_zone: str) -> Dict[str, Any]:
        """Generate location metadata."""
        # Base coordinates (San Francisco area)
        base_lat, base_lon = 37.7749, -122.4194
        
        # Add small random offset for zone
        lat_offset = random.uniform(-0.001, 0.001)
        lon_offset = random.uniform(-0.001, 0.001)
        
        return {
            "zone": location_zone,
            "lat": base_lat + lat_offset,
            "lon": base_lon + lon_offset,
            "description": self._get_zone_description(location_zone)
        }
    
    def _get_zone_description(self, zone: str) -> str:
        """Get human-readable zone description."""
        descriptions = {
            "gate": "Main entrance gate area",
            "parking": "Parking lot and vehicle area",
            "building": "Building perimeter and entrance",
            "fence": "Perimeter fence line",
            "restricted": "Restricted access area",
            "loading_dock": "Loading and delivery area",
            "public": "Public accessible area",
            "prohibited": "No access zone"
        }
        return descriptions.get(zone, f"{zone} area")
    
    def _generate_frame_description(
        self,
        detections: List[Detection],
        location_zone: str,
        scenario: SecurityScenario,
        time_of_day: TimeOfDay
    ) -> str:
        """Generate human-readable frame description."""
        # Count objects by class
        object_counts = {}
        for detection in detections:
            obj_class = detection.class_name
            object_counts[obj_class] = object_counts.get(obj_class, 0) + 1
        
        # Build description parts
        description_parts = []
        
        # Time context
        time_context = {
            TimeOfDay.DAWN: "during dawn hours",
            TimeOfDay.MORNING: "in the morning",
            TimeOfDay.AFTERNOON: "during afternoon",
            TimeOfDay.EVENING: "in the evening",
            TimeOfDay.NIGHT: "at night"
        }.get(time_of_day, "")
        
        # Object descriptions
        object_descriptions = []
        for obj_class, count in object_counts.items():
            if count == 1:
                obj_desc = f"one {obj_class}"
            else:
                obj_desc = f"{count} {obj_class}s" if count > 1 else f"{count} {obj_class}"
            
            # Add attributes if available
            detection = next(d for d in detections if d.class_name == obj_class)
            if detection.attributes:
                attrs = []
                if "color" in detection.attributes:
                    attrs.append(detection.attributes["color"])
                if "activity" in detection.attributes:
                    attrs.append(detection.attributes["activity"])
                
                if attrs:
                    obj_desc = f"{' '.join(attrs)} {obj_desc}"
            
            object_descriptions.append(obj_desc)
        
        # Combine object descriptions
        if len(object_descriptions) == 1:
            objects_text = object_descriptions[0]
        elif len(object_descriptions) == 2:
            objects_text = f"{object_descriptions[0]} and {object_descriptions[1]}"
        else:
            objects_text = f"{', '.join(object_descriptions[:-1])}, and {object_descriptions[-1]}"
        
        # Location context
        zone_desc = self._get_zone_description(location_zone)
        
        # Scenario context
        scenario_context = self._get_scenario_description_context(scenario)
        
        # Build final description
        description = f"{objects_text.capitalize()} observed at {zone_desc.lower()}"
        
        if time_context:
            description += f" {time_context}"
        
        if scenario_context:
            description += f". {scenario_context}"
        
        return description
    
    def _get_scenario_description_context(self, scenario: SecurityScenario) -> str:
        """Get additional context for scenario descriptions."""
        contexts = {
            SecurityScenario.SUSPICIOUS_PERSON: "Behavior appears suspicious and requires monitoring",
            SecurityScenario.UNAUTHORIZED_VEHICLE: "Vehicle access may be unauthorized for this area",
            SecurityScenario.PERIMETER_BREACH: "Possible security perimeter breach detected",
            SecurityScenario.AFTER_HOURS_ACTIVITY: "Activity occurring outside normal business hours",
            SecurityScenario.LOITERING: "Subject appears to be loitering in the area",
            SecurityScenario.EMERGENCY_SITUATION: "Emergency situation may be developing",
            SecurityScenario.MAINTENANCE_WORK: "Maintenance or service work appears to be in progress"
        }
        return contexts.get(scenario, "")
    
    def _get_time_of_day(self, timestamp: datetime) -> TimeOfDay:
        """Determine time of day category from timestamp."""
        hour = timestamp.hour
        
        if 5 <= hour < 7:
            return TimeOfDay.DAWN
        elif 7 <= hour < 12:
            return TimeOfDay.MORNING
        elif 12 <= hour < 17:
            return TimeOfDay.AFTERNOON
        elif 17 <= hour < 20:
            return TimeOfDay.EVENING
        else:
            return TimeOfDay.NIGHT
    
    def _generate_weather_condition(self, timestamp: datetime) -> str:
        """Generate weather condition."""
        conditions = ["clear", "partly_cloudy", "overcast", "light_rain", "fog"]
        weights = [0.4, 0.25, 0.15, 0.1, 0.1]
        
        return random.choices(conditions, weights=weights)[0]
    
    def _get_visibility_level(self, weather: str, time_of_day: TimeOfDay) -> str:
        """Get visibility level based on weather and time."""
        if weather in ["fog", "heavy_rain"]:
            return "low"
        elif weather in ["light_rain", "overcast"] or time_of_day == TimeOfDay.NIGHT:
            return "medium"
        else:
            return "high"
    
    def _calculate_frame_quality(self, weather: str, visibility: str, time_of_day: TimeOfDay) -> float:
        """Calculate frame quality score."""
        quality = 1.0
        
        # Weather impact
        if weather == "fog":
            quality *= 0.6
        elif weather in ["light_rain", "overcast"]:
            quality *= 0.8
        
        # Time of day impact
        if time_of_day == TimeOfDay.NIGHT:
            quality *= 0.7
        elif time_of_day in [TimeOfDay.DAWN, TimeOfDay.EVENING]:
            quality *= 0.85
        
        # Add small random variation
        quality += random.uniform(-0.1, 0.05)
        
        return max(0.3, min(1.0, quality))
    
    def _generate_analysis_notes(
        self,
        scenario: SecurityScenario,
        detections: List[Detection],
        time_of_day: TimeOfDay
    ) -> str:
        """Generate analysis notes for security assessment."""
        notes = []
        
        # Scenario-specific notes
        if scenario == SecurityScenario.SUSPICIOUS_PERSON:
            notes.append("Subject behavior warrants continued monitoring")
        elif scenario == SecurityScenario.UNAUTHORIZED_VEHICLE:
            notes.append("Vehicle authorization should be verified")
        elif scenario == SecurityScenario.AFTER_HOURS_ACTIVITY and time_of_day == TimeOfDay.NIGHT:
            notes.append("After-hours activity detected - security alert recommended")
        
        # Detection-specific notes
        high_confidence_detections = [d for d in detections if d.confidence > 0.9]
        if high_confidence_detections:
            notes.append(f"High confidence detections: {len(high_confidence_detections)}")
        
        low_confidence_detections = [d for d in detections if d.confidence < 0.5]
        if low_confidence_detections:
            notes.append(f"Low confidence detections require verification: {len(low_confidence_detections)}")
        
        return "; ".join(notes) if notes else None
    
    def _get_incident_scenario_for_phase(
        self,
        incident_type: SecurityScenario,
        phase: str
    ) -> SecurityScenario:
        """Get scenario variant for incident phase."""
        if phase == "approach":
            return SecurityScenario.NORMAL_ACTIVITY
        elif phase == "incident":
            return incident_type
        elif phase == "escalation":
            if incident_type == SecurityScenario.SUSPICIOUS_PERSON:
                return SecurityScenario.PERIMETER_BREACH
            elif incident_type == SecurityScenario.UNAUTHORIZED_VEHICLE:
                return SecurityScenario.AFTER_HOURS_ACTIVITY
            else:
                return incident_type
        else:  # resolution
            return SecurityScenario.NORMAL_ACTIVITY


def generate_security_scenario(
    scenario_type: SecurityScenario = SecurityScenario.NORMAL_ACTIVITY,
    frame_count: int = 5,
    location_zone: str = "gate"
) -> List[Dict[str, Any]]:
    """
    Convenience function to generate security scenario frames.
    
    Args:
        scenario_type: Type of security scenario
        frame_count: Number of frames to generate
        location_zone: Security zone location
        
    Returns:
        List[Dict[str, Any]]: Generated frame data
        
    Example:
        >>> frames = generate_security_scenario(
        ...     SecurityScenario.SUSPICIOUS_PERSON,
        ...     frame_count=3
        ... )
        >>> len(frames)
        3
    """
    simulator = FrameSimulator()
    frames = simulator.generate_frame_sequence(
        start_frame_id=1,
        count=frame_count,
        scenario=scenario_type
    )
    
    return [frame.to_dict() for frame in frames]


# Predefined security scenarios for testing
SECURITY_TEST_SCENARIOS = {
    "normal_parking": {
        "scenario": SecurityScenario.NORMAL_ACTIVITY,
        "location": "parking",
        "objects": ["car", "car", "person"]
    },
    "suspicious_person_at_fence": {
        "scenario": SecurityScenario.SUSPICIOUS_PERSON,
        "location": "fence", 
        "objects": ["person"]
    },
    "unauthorized_truck": {
        "scenario": SecurityScenario.UNAUTHORIZED_VEHICLE,
        "location": "restricted",
        "objects": ["truck", "person"]
    },
    "after_hours_activity": {
        "scenario": SecurityScenario.AFTER_HOURS_ACTIVITY,
        "location": "building",
        "time": TimeOfDay.NIGHT,
        "objects": ["person", "van"]
    },
    "crowd_at_entrance": {
        "scenario": SecurityScenario.CROWD_GATHERING,
        "location": "gate",
        "objects": ["people", "person", "person", "person"]
    }
}