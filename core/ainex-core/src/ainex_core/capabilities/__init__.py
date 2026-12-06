"""Capability definitions and registry."""

from .registry import (
    CapabilityRegistry,
    CapabilityUnavailableError,
    InvalidParametersError,
)

__all__ = ["CapabilityRegistry", "CapabilityUnavailableError", "InvalidParametersError"]
