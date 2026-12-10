from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

LocationName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class LocationIn(BaseModel):
    """An observing site: φ, λ in degrees, height in metres, Bortle sky class 1..9."""

    name: LocationName
    lat: Annotated[float, Field(ge=-90, le=90)]
    lon: Annotated[float, Field(ge=-180, le=180)]
    elevation_m: Annotated[int, Field(ge=-500, le=9000)] = 0
    bortle: Annotated[int, Field(ge=1, le=9)]
    is_default: bool = False


class LocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    lat: float
    lon: float
    elevation_m: int
    bortle: int
    is_default: bool
