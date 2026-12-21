"""Re-export shared fault store for service A."""
from simulated_services.common.faults import FaultState, FaultStore

__all__ = ["FaultState", "FaultStore"]
