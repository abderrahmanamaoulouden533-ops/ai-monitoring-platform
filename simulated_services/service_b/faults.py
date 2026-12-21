"""Re-export shared fault store for service B."""
from simulated_services.common.faults import FaultState, FaultStore

__all__ = ["FaultState", "FaultStore"]
