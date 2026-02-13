"""
Realistic drone telemetry data simulator.

This module generates authentic drone telemetry including GPS coordinates,
flight patterns, sensor readings, and environmental conditions for security
monitoring scenarios.
"""

import math
import random
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum

from ..config.constants import (
    MIN_GPS_LATITUDE, MAX_GPS_LATITUDE,
    MIN_GPS_LONGITUDE, MAX_GPS_LONGITUDE,
    MIN_ALTITUDE_METERS, MAX_ALTITUDE_METERS
)
from ..utils.helpers import get_timestamp
from ..utils.validators import validate_gps_coordinates, validate_telemetry_data
from ..utils.exceptions import ValidationError

logger = logging.getLogger(__name__)


class FlightPattern(Enum):
    """Enumeration of flight patterns for drone simulation."""
    CIRCULAR = "circular"
    LINEAR = "linear" 
    GRID = "grid"
    PERIMETER = "perimeter"
    WAYPOINT = "waypoint"
    HOVER = "hover"
    SEARCH = "search"
    PATROL = "patrol"


class WeatherCondition(Enum):
    """Weather conditions affecting drone operations."""
    CLEAR = "clear"
    PARTLY_CLOUDY = "partly_cloudy"
    OVERCAST = "overcast"
    LIGHT_RAIN = "light_rain"
    FOG = "fog"
    WINDY = "windy"
    STORMY = "stormy"


@dataclass
class TelemetryPoint:
    """
    Single telemetry data point from drone sensors.
    
    Attributes:
        timestamp: ISO timestamp of reading
        gps_lat: GPS latitude in degrees
        gps_lon: GPS longitude in degrees  
        altitude_meters: Altitude above ground level in meters
        speed_mps: Ground speed in meters per second
        heading_degrees: Heading direction in degrees (0-360)
        camera_pitch: Camera pitch angle in degrees (-90 to 90)
        camera_yaw: Camera yaw angle in degrees (-180 to 180)
        camera_roll: Camera roll angle in degrees (-180 to 180)
        battery_percent: Battery charge percentage (0-100)
        signal_strength: Signal strength percentage (0-100)
        weather_condition: Current weather condition
        visibility_level: Visibility level (low, medium, high)
        sensor_data: Additional sensor readings
    """
    timestamp: str
    gps_lat: float
    gps_lon: float
    altitude_meters: float
    speed_mps: float
    heading_degrees: float
    camera_pitch: float = -45.0
    camera_yaw: float = 0.0
    camera_roll: float = 0.0
    battery_percent: float = 100.0
    signal_strength: float = 100.0
    weather_condition: str = WeatherCondition.CLEAR.value
    visibility_level: str = "high"
    sensor_data: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        """Validate telemetry data after initialization."""
        if self.sensor_data is None:
            self.sensor_data = {}
        
        # Validate GPS coordinates
        validate_gps_coordinates(self.gps_lat, self.gps_lon)
        
        # Validate ranges
        if not (MIN_ALTITUDE_METERS <= self.altitude_meters <= MAX_ALTITUDE_METERS):
            raise ValidationError(f"Altitude {self.altitude_meters}m outside valid range")
        
        if not (0 <= self.battery_percent <= 100):
            raise ValidationError(f"Battery percentage {self.battery_percent} outside valid range")


class TelemetrySimulator:
    """
    Advanced telemetry data simulator for drone security scenarios.
    
    This simulator generates realistic telemetry data including flight patterns,
    environmental conditions, and sensor readings that match real drone operations.
    """
    
    def __init__(
        self,
        center_lat: float = 37.7749,
        center_lon: float = -122.4194,
        flight_radius: float = 200.0,
        base_altitude: float = 50.0,
        max_speed: float = 10.0,
        battery_drain_rate: float = 0.1,
    ):
        """
        Initialize telemetry simulator.
        
        Args:
            center_lat: Center latitude for flight operations
            center_lon: Center longitude for flight operations
            flight_radius: Maximum flight radius in meters
            base_altitude: Base flight altitude in meters
            max_speed: Maximum speed in m/s
            battery_drain_rate: Battery drain rate per minute
        """
        self.center_lat = center_lat
        self.center_lon = center_lon
        self.flight_radius = flight_radius
        self.base_altitude = base_altitude
        self.max_speed = max_speed
        self.battery_drain_rate = battery_drain_rate
        
        # Internal state
        self.current_battery = 100.0
        self.flight_time_minutes = 0.0
        self.weather_seed = random.randint(1, 1000)
        
        # Validate center coordinates
        validate_gps_coordinates(center_lat, center_lon)
        logger.info(f"Telemetry simulator initialized at ({center_lat:.6f}, {center_lon:.6f})")
    
    def generate_flight_path(
        self,
        pattern: FlightPattern,
        duration_minutes: float = 30.0,
        waypoints: Optional[List[Tuple[float, float]]] = None,
        start_time: Optional[datetime] = None
    ) -> List[TelemetryPoint]:
        """
        Generate complete flight path telemetry data.
        
        Args:
            pattern: Flight pattern to generate
            duration_minutes: Flight duration in minutes
            waypoints: Custom waypoints for waypoint pattern
            start_time: Flight start time
            
        Returns:
            List[TelemetryPoint]: Complete flight telemetry
            
        Example:
            >>> sim = TelemetrySimulator()
            >>> telemetry = sim.generate_flight_path(FlightPattern.CIRCULAR, 15.0)
            >>> len(telemetry)
            30  # 15 minutes * 2 points per minute
        """
        if start_time is None:
            start_time = datetime.utcnow()
        
        telemetry_points = []
        points_per_minute = 2  # 30-second intervals
        total_points = int(duration_minutes * points_per_minute)
        
        logger.info(f"Generating {pattern.value} flight path: {total_points} points over {duration_minutes} minutes")
        
        for i in range(total_points):
            # Calculate time offset
            time_offset = timedelta(seconds=i * 30)  # 30-second intervals
            current_time = start_time + time_offset
            
            # Calculate position based on pattern
            lat, lon = self._calculate_position(pattern, i, total_points, waypoints)
            
            # Calculate altitude with variation
            altitude = self._calculate_altitude(i, total_points)
            
            # Calculate speed and heading
            speed = self._calculate_speed(pattern, i, total_points)
            heading = self._calculate_heading(pattern, i, total_points)
            
            # Calculate camera angles
            camera_pitch, camera_yaw, camera_roll = self._calculate_camera_angles(i, total_points)
            
            # Update battery and signal
            self.current_battery = max(0, self.current_battery - (self.battery_drain_rate / points_per_minute))
            signal_strength = self._calculate_signal_strength(lat, lon)
            
            # Generate weather and visibility
            weather = self._get_weather_condition(current_time)
            visibility = self._get_visibility_level(weather, current_time)
            
            # Create telemetry point
            telemetry_point = TelemetryPoint(
                timestamp=current_time.isoformat() + 'Z',
                gps_lat=lat,
                gps_lon=lon,
                altitude_meters=altitude,
                speed_mps=speed,
                heading_degrees=heading,
                camera_pitch=camera_pitch,
                camera_yaw=camera_yaw,
                camera_roll=camera_roll,
                battery_percent=self.current_battery,
                signal_strength=signal_strength,
                weather_condition=weather.value,
                visibility_level=visibility,
                sensor_data=self._generate_sensor_data(current_time)
            )
            
            telemetry_points.append(telemetry_point)
        
        logger.info(f"Generated {len(telemetry_points)} telemetry points")
        return telemetry_points
    
    def _calculate_position(
        self,
        pattern: FlightPattern,
        point_index: int,
        total_points: int,
        waypoints: Optional[List[Tuple[float, float]]] = None
    ) -> Tuple[float, float]:
        """Calculate GPS position based on flight pattern."""
        progress = point_index / max(1, total_points - 1)
        
        if pattern == FlightPattern.CIRCULAR:
            # Circular pattern around center point
            angle = progress * 2 * math.pi
            radius_meters = self.flight_radius * (0.7 + 0.3 * math.sin(progress * 4 * math.pi))
            
            # Convert meters to degrees (approximate)
            lat_offset = (radius_meters * math.cos(angle)) / 111000  # ~111km per degree
            lon_offset = (radius_meters * math.sin(angle)) / (111000 * math.cos(math.radians(self.center_lat)))
            
            return self.center_lat + lat_offset, self.center_lon + lon_offset
        
        elif pattern == FlightPattern.LINEAR:
            # Linear flight path
            lat_offset = (self.flight_radius * progress) / 111000
            lon_offset = (self.flight_radius * progress * 0.5) / (111000 * math.cos(math.radians(self.center_lat)))
            
            return self.center_lat + lat_offset, self.center_lon + lon_offset
        
        elif pattern == FlightPattern.GRID:
            # Grid search pattern
            grid_size = 5
            grid_progress = (point_index % (total_points // grid_size)) / (total_points // grid_size - 1) if total_points > grid_size else 0
            row = point_index // (total_points // grid_size)
            
            lat_offset = (self.flight_radius * (row / grid_size - 0.5)) / 111000
            lon_offset = (self.flight_radius * (grid_progress - 0.5)) / (111000 * math.cos(math.radians(self.center_lat)))
            
            return self.center_lat + lat_offset, self.center_lon + lon_offset
        
        elif pattern == FlightPattern.PERIMETER:
            # Perimeter patrol
            sides = 4
            side_progress = (progress * sides) % 1.0
            side = int(progress * sides)
            
            if side == 0:  # North side
                lat_offset = self.flight_radius / 111000
                lon_offset = (self.flight_radius * (side_progress - 0.5)) / (111000 * math.cos(math.radians(self.center_lat)))
            elif side == 1:  # East side
                lat_offset = (self.flight_radius * (0.5 - side_progress)) / 111000
                lon_offset = self.flight_radius / (111000 * math.cos(math.radians(self.center_lat)))
            elif side == 2:  # South side
                lat_offset = -self.flight_radius / 111000
                lon_offset = (self.flight_radius * (0.5 - side_progress)) / (111000 * math.cos(math.radians(self.center_lat)))
            else:  # West side
                lat_offset = (self.flight_radius * (side_progress - 0.5)) / 111000
                lon_offset = -self.flight_radius / (111000 * math.cos(math.radians(self.center_lat)))
            
            return self.center_lat + lat_offset, self.center_lon + lon_offset
        
        elif pattern == FlightPattern.WAYPOINT and waypoints:
            # Follow waypoints
            if len(waypoints) < 2:
                return self.center_lat, self.center_lon
            
            segment_progress = progress * (len(waypoints) - 1)
            segment_index = int(segment_progress)
            segment_local_progress = segment_progress - segment_index
            
            if segment_index >= len(waypoints) - 1:
                return waypoints[-1]
            
            # Interpolate between waypoints
            start_lat, start_lon = waypoints[segment_index]
            end_lat, end_lon = waypoints[segment_index + 1]
            
            lat = start_lat + (end_lat - start_lat) * segment_local_progress
            lon = start_lon + (end_lon - start_lon) * segment_local_progress
            
            return lat, lon
        
        elif pattern == FlightPattern.HOVER:
            # Hover with slight drift
            drift_radius = 5.0  # 5 meter drift radius
            drift_angle = progress * 2 * math.pi + math.sin(progress * 8 * math.pi) * 0.5
            
            lat_offset = (drift_radius * math.cos(drift_angle)) / 111000
            lon_offset = (drift_radius * math.sin(drift_angle)) / (111000 * math.cos(math.radians(self.center_lat)))
            
            return self.center_lat + lat_offset, self.center_lon + lon_offset
        
        else:  # Default to circular
            return self._calculate_position(FlightPattern.CIRCULAR, point_index, total_points)
    
    def _calculate_altitude(self, point_index: int, total_points: int) -> float:
        """Calculate altitude with realistic variations."""
        progress = point_index / max(1, total_points - 1)
        
        # Base altitude with variations
        altitude_variation = 10.0 * math.sin(progress * 4 * math.pi)  # ±10m variation
        wind_effect = 3.0 * math.sin(progress * 12 * math.pi)  # Wind turbulence
        
        altitude = self.base_altitude + altitude_variation + wind_effect
        
        # Ensure within valid range
        return max(MIN_ALTITUDE_METERS, min(MAX_ALTITUDE_METERS, altitude))
    
    def _calculate_speed(self, pattern: FlightPattern, point_index: int, total_points: int) -> float:
        """Calculate realistic flight speed."""
        progress = point_index / max(1, total_points - 1)
        
        if pattern == FlightPattern.HOVER:
            return 0.2 + 0.3 * random.random()  # Nearly stationary with drift
        elif pattern == FlightPattern.SEARCH:
            return self.max_speed * 0.3 + 0.2 * math.sin(progress * 8 * math.pi)
        else:
            base_speed = self.max_speed * 0.7
            speed_variation = self.max_speed * 0.3 * math.sin(progress * 6 * math.pi)
            return max(0.5, base_speed + speed_variation)
    
    def _calculate_heading(self, pattern: FlightPattern, point_index: int, total_points: int) -> float:
        """Calculate flight heading in degrees."""
        progress = point_index / max(1, total_points - 1)
        
        if pattern == FlightPattern.CIRCULAR:
            # Tangent to circle
            angle = progress * 2 * math.pi
            heading = (math.degrees(angle) + 90) % 360
        elif pattern == FlightPattern.LINEAR:
            heading = 45.0 + 10 * math.sin(progress * 4 * math.pi)  # Mostly northeast
        elif pattern == FlightPattern.PERIMETER:
            # Follow perimeter
            sides = 4
            side = int(progress * sides)
            headings = [90, 180, 270, 0]  # N, E, S, W
            heading = headings[side % 4]
        else:
            heading = 180 * progress + 30 * math.sin(progress * 8 * math.pi)
        
        return heading % 360
    
    def _calculate_camera_angles(self, point_index: int, total_points: int) -> Tuple[float, float, float]:
        """Calculate camera gimbal angles."""
        progress = point_index / max(1, total_points - 1)
        
        # Camera pitch (looking down with variations)
        pitch = -45.0 + 15 * math.sin(progress * 3 * math.pi)
        
        # Camera yaw (following flight direction with scanning)
        yaw = 30 * math.sin(progress * 5 * math.pi)
        
        # Camera roll (stabilization with slight movements)
        roll = 5 * math.sin(progress * 7 * math.pi)
        
        return pitch, yaw, roll
    
    def _calculate_signal_strength(self, lat: float, lon: float) -> float:
        """Calculate signal strength based on position."""
        # Distance from center affects signal strength
        distance = math.sqrt((lat - self.center_lat)**2 + (lon - self.center_lon)**2)
        max_distance = self.flight_radius / 111000  # Convert to degrees
        
        # Signal strength decreases with distance
        base_strength = max(20, 100 - (distance / max_distance) * 50)
        
        # Add random variations
        signal_noise = random.uniform(-10, 10)
        
        return max(0, min(100, base_strength + signal_noise))
    
    def _get_weather_condition(self, current_time: datetime) -> WeatherCondition:
        """Get weather condition based on time and seed."""
        # Use time-based seed for consistent weather patterns
        hour = current_time.hour
        day_progress = hour / 24.0
        
        # Weather tends to change throughout the day
        weather_value = math.sin(day_progress * 2 * math.pi + self.weather_seed)
        
        if weather_value > 0.7:
            return WeatherCondition.CLEAR
        elif weather_value > 0.3:
            return WeatherCondition.PARTLY_CLOUDY
        elif weather_value > 0.0:
            return WeatherCondition.OVERCAST
        elif weather_value > -0.3:
            return WeatherCondition.FOG
        else:
            return WeatherCondition.LIGHT_RAIN
    
    def _get_visibility_level(self, weather: WeatherCondition, current_time: datetime) -> str:
        """Get visibility level based on weather and time."""
        hour = current_time.hour
        
        # Night reduces visibility
        if hour < 6 or hour > 20:
            base_visibility = "medium"
        else:
            base_visibility = "high"
        
        # Weather affects visibility
        if weather in [WeatherCondition.FOG, WeatherCondition.STORMY]:
            return "low"
        elif weather in [WeatherCondition.LIGHT_RAIN, WeatherCondition.OVERCAST]:
            return "medium" if base_visibility == "high" else "low"
        else:
            return base_visibility
    
    def _generate_sensor_data(self, current_time: datetime) -> Dict[str, Any]:
        """Generate additional sensor readings."""
        return {
            "gps_accuracy": random.uniform(1.0, 5.0),  # GPS accuracy in meters
            "compass_heading": random.uniform(0, 360),  # Magnetic compass
            "accelerometer": {
                "x": random.uniform(-0.5, 0.5),
                "y": random.uniform(-0.5, 0.5), 
                "z": random.uniform(9.5, 10.5)  # Gravity + vibrations
            },
            "gyroscope": {
                "pitch_rate": random.uniform(-5, 5),
                "yaw_rate": random.uniform(-5, 5),
                "roll_rate": random.uniform(-5, 5)
            },
            "barometer": {
                "pressure_hpa": random.uniform(1010, 1020),
                "temperature_c": random.uniform(15, 25)
            },
            "wind": {
                "speed_mps": random.uniform(0, 8),
                "direction_deg": random.uniform(0, 360)
            }
        }
    
    def generate_security_patrol_telemetry(
        self,
        patrol_points: List[Tuple[float, float, str]],
        duration_minutes: float = 45.0,
        start_time: Optional[datetime] = None
    ) -> List[TelemetryPoint]:
        """
        Generate telemetry for security patrol mission.
        
        Args:
            patrol_points: List of (lat, lon, zone_name) patrol points
            duration_minutes: Total patrol duration
            start_time: Mission start time
            
        Returns:
            List[TelemetryPoint]: Security patrol telemetry
        """
        if not patrol_points:
            raise ValueError("At least one patrol point required")
        
        if start_time is None:
            start_time = datetime.utcnow()
        
        # Convert patrol points to waypoints
        waypoints = [(lat, lon) for lat, lon, _ in patrol_points]
        
        logger.info(f"Generating security patrol telemetry: {len(patrol_points)} patrol points")
        
        return self.generate_flight_path(
            pattern=FlightPattern.WAYPOINT,
            duration_minutes=duration_minutes,
            waypoints=waypoints,
            start_time=start_time
        )
    
    def export_telemetry_data(
        self,
        telemetry_points: List[TelemetryPoint],
        format_type: str = "json"
    ) -> Dict[str, Any]:
        """
        Export telemetry data in specified format.
        
        Args:
            telemetry_points: Telemetry data to export
            format_type: Export format ("json", "csv", "kml")
            
        Returns:
            Dict[str, Any]: Exported data structure
        """
        if format_type == "json":
            return {
                "mission_data": {
                    "total_points": len(telemetry_points),
                    "start_time": telemetry_points[0].timestamp if telemetry_points else None,
                    "end_time": telemetry_points[-1].timestamp if telemetry_points else None,
                    "center_coordinates": [self.center_lat, self.center_lon],
                    "flight_radius_meters": self.flight_radius
                },
                "telemetry": [asdict(point) for point in telemetry_points]
            }
        else:
            raise NotImplementedError(f"Export format {format_type} not implemented")


def generate_flight_path(
    center_lat: float = 37.7749,
    center_lon: float = -122.4194,
    pattern: FlightPattern = FlightPattern.CIRCULAR,
    duration_minutes: float = 30.0,
    **kwargs
) -> List[Dict[str, Any]]:
    """
    Convenience function to generate flight path telemetry.
    
    Args:
        center_lat: Center latitude
        center_lon: Center longitude
        pattern: Flight pattern
        duration_minutes: Flight duration
        **kwargs: Additional simulator parameters
        
    Returns:
        List[Dict[str, Any]]: Telemetry data as dictionaries
        
    Example:
        >>> telemetry = generate_flight_path(
        ...     pattern=FlightPattern.CIRCULAR,
        ...     duration_minutes=15.0
        ... )
        >>> len(telemetry)
        30
    """
    simulator = TelemetrySimulator(center_lat, center_lon, **kwargs)
    telemetry_points = simulator.generate_flight_path(pattern, duration_minutes)
    
    return [asdict(point) for point in telemetry_points]


# Predefined security patrol routes
SECURITY_PATROL_ROUTES = {
    "perimeter_patrol": [
        (37.7749, -122.4194, "main_gate"),
        (37.7759, -122.4194, "north_fence"),
        (37.7759, -122.4184, "northeast_corner"),
        (37.7749, -122.4184, "east_fence"),
        (37.7739, -122.4184, "southeast_corner"),
        (37.7739, -122.4194, "south_fence"),
        (37.7739, -122.4204, "southwest_corner"),
        (37.7749, -122.4204, "west_fence"),
        (37.7759, -122.4204, "northwest_corner"),
    ],
    "building_inspection": [
        (37.7749, -122.4194, "building_entrance"),
        (37.7751, -122.4192, "building_north"),
        (37.7751, -122.4196, "building_south"),
        (37.7747, -122.4196, "loading_dock"),
        (37.7747, -122.4192, "parking_area"),
    ],
    "quick_sweep": [
        (37.7749, -122.4194, "center"),
        (37.7754, -122.4189, "northeast"),
        (37.7744, -122.4189, "southeast"),
        (37.7744, -122.4199, "southwest"),
        (37.7754, -122.4199, "northwest"),
    ]
}