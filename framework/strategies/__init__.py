"""
Strategies module for QuantFramework.
"""

from .base import BaseStrategy
from .momentum import MomentumStrategy, SimpleMovingAverageStrategy

__all__ = ["BaseStrategy", "MomentumStrategy", "SimpleMovingAverageStrategy"]
