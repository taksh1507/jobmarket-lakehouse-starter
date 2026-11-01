"""Registry of all 18 target recruitment API adapters."""
from typing import Dict, List, Optional
from jobmarket.adapters.base import BaseAdapter
from jobmarket.adapters.greenhouse import GreenhouseAdapter
from jobmarket.adapters.lever import LeverAdapter
from jobmarket.adapters.ashby import AshbyAdapter
from jobmarket.adapters.smartrecruiters import SmartRecruitersAdapter
from jobmarket.adapters.workable import WorkableAdapter
from jobmarket.adapters.recruitee import RecruiteeAdapter
from jobmarket.adapters.personio import PersonioAdapter
from jobmarket.adapters.workday import WorkdayAdapter
from jobmarket.adapters.breezy import BreezyAdapter
from jobmarket.adapters.teamtailor import TeamtailorAdapter
from jobmarket.adapters.rippling import RipplingAdapter
from jobmarket.adapters.bamboohr import BambooHRAdapter
from jobmarket.adapters.adzuna import AdzunaAdapter
from jobmarket.adapters.jooble import JoobleAdapter
from jobmarket.adapters.himalayas import HimalayasAdapter
from jobmarket.adapters.remotive import RemotiveAdapter
from jobmarket.adapters.arbeitnow import ArbeitnowAdapter
from jobmarket.adapters.usajobs import USAJobsAdapter


class AdapterRegistry:
    """Central registry providing lookup and lifecycle management for all source adapters."""

    def __init__(self):
        self._adapters: Dict[str, BaseAdapter] = {
            "greenhouse": GreenhouseAdapter(),
            "lever": LeverAdapter(),
            "ashby": AshbyAdapter(),
            "smartrecruiters": SmartRecruitersAdapter(),
            "workable": WorkableAdapter(),
            "recruitee": RecruiteeAdapter(),
            "personio": PersonioAdapter(),
            "workday": WorkdayAdapter(),
            "breezy": BreezyAdapter(),
            "teamtailor": TeamtailorAdapter(),
            "rippling": RipplingAdapter(),
            "bamboohr": BambooHRAdapter(),
            "adzuna": AdzunaAdapter(),
            "jooble": JoobleAdapter(),
            "himalayas": HimalayasAdapter(),
            "remotive": RemotiveAdapter(),
            "arbeitnow": ArbeitnowAdapter(),
            "usajobs": USAJobsAdapter(),
        }

    def get(self, name: str) -> Optional[BaseAdapter]:
        """Retrieve an adapter by case-insensitive name."""
        return self._adapters.get(name.lower().strip())

    def list_all(self) -> List[BaseAdapter]:
        """Return all 18 registered adapters."""
        return list(self._adapters.values())

    def list_names(self) -> List[str]:
        """Return list of all registered source names."""
        return list(self._adapters.keys())

    def __len__(self) -> int:
        return len(self._adapters)

    def __contains__(self, name: str) -> bool:
        return name.lower().strip() in self._adapters


# Global registry singleton
registry = AdapterRegistry()

