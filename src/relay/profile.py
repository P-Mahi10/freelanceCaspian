"""Freelancer profile used to guide Relay's replies."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    business: str = "Service Provider"
    services: str = "General freelance services"
    tone: str = "Professional"
    portfolio: str = "Not provided"
