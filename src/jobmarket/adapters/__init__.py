"""Adapters package."""
from jobmarket.adapters.base import BaseAdapter
from jobmarket.adapters.registry import registry, AdapterRegistry

__all__ = ["BaseAdapter", "registry", "AdapterRegistry"]

