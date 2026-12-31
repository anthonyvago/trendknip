"""TrendKnip backend: trending videos in, captioned vertical clips out."""

from .privacy import turn_off_telemetry

# Before any other import: the libraries read these switches when they load.
turn_off_telemetry()

__version__ = "0.1.1"

__all__ = ["__version__"]
