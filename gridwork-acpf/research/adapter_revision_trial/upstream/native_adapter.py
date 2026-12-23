"""Use the shipped pandapower adapter in the native release controls."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from regulation_audit.pandapower_adapter import prepare_pandapower_case


def prepare(case, fix_taps=True, aggregate_pv=False):
    return prepare_pandapower_case(case, normalize_taps=fix_taps, aggregate_pv=aggregate_pv)
