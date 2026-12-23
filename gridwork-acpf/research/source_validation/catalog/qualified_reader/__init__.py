"""Portable PowerArena source review with a narrow terminal bus-name extension."""
import importlib.util
from pathlib import Path
import sys

CATALOG = Path(__file__).resolve().parent.parent
GRID = CATALOG.parents[2]
BRIDGE = GRID / "research/diagnostic_extension/arena_bridge"
sys.path[:0] = [str(BRIDGE), str(CATALOG)]
from bus_names_v1 import parse_bus_names as parse_source

VERSION = "powerarena-bus-name-reader/1.1.0"

# Load a private instance so users can import both readers in either order.
_spec = importlib.util.spec_from_file_location("_bus_name_review_bridge", BRIDGE / "bridge.py")
_bridge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bridge)
_bridge.parse_source = parse_source
_original_measure = _bridge.measure


def measure(archive, source, tolerance=1e-6):
    """Review the original bytes and archive with the qualified literal grammar."""
    receipt = _original_measure(archive, source, tolerance)
    receipt["source_reader_version"] = VERSION
    return receipt


# Delegate CLI validation, exit codes and protected output paths to the same engine.
_bridge.measure = measure
main = _bridge.main
