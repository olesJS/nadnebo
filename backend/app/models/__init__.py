"""SQLAlchemy models for all 19 tables of SPEC §6. Importing this package registers them."""

from app.models.base import Base
from app.models.catalog import (
    OrbitalElements,
    PassPrediction,
    Satellite,
    SatelliteGroup,
    SatelliteGroupMember,
)
from app.models.clubs import Club, ClubGear, ClubMember, Event, EventRegistration, GearBooking
from app.models.observations import Observation, ObservationPhoto
from app.models.system import ImportRun, ModelSetting, WeatherForecast
from app.models.users import Location, Notification, User

__all__ = [
    "Base",
    "Club",
    "ClubGear",
    "ClubMember",
    "Event",
    "EventRegistration",
    "GearBooking",
    "ImportRun",
    "Location",
    "ModelSetting",
    "Notification",
    "Observation",
    "ObservationPhoto",
    "OrbitalElements",
    "PassPrediction",
    "Satellite",
    "SatelliteGroup",
    "SatelliteGroupMember",
    "User",
    "WeatherForecast",
]
