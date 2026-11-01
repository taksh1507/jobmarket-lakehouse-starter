"""Config package."""
from jobmarket.config.settings import Settings, settings
from jobmarket.config.providers import PROVIDER_CATALOG, ProviderMeta, AuthType, ProviderCategory

__all__ = ["Settings", "settings", "PROVIDER_CATALOG", "ProviderMeta", "AuthType", "ProviderCategory"]

