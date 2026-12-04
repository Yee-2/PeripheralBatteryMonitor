"""Vendor hardware control adapter registry."""

from src.controls.vendors.asus_rog import AsusRogControlAdapter
from src.controls.vendors.base import VendorControlAdapter
from src.controls.vendors.compx import CompxControlAdapter
from src.controls.vendors.corsair import CorsairControlAdapter
from src.controls.vendors.hyperx import HyperxControlAdapter
from src.controls.vendors.logitech import LogitechControlAdapter
from src.controls.vendors.mchose import MchoseControlAdapter
from src.controls.vendors.razer import RazerControlAdapter
from src.controls.vendors.steelseries import SteelSeriesControlAdapter

ALL_VENDOR_ADAPTERS: list[VendorControlAdapter] = [
    LogitechControlAdapter(),
    MchoseControlAdapter(),
    RazerControlAdapter(),
    SteelSeriesControlAdapter(),
    CorsairControlAdapter(),
    HyperxControlAdapter(),
    AsusRogControlAdapter(),
    CompxControlAdapter(),
]

__all__ = [
    "ALL_VENDOR_ADAPTERS",
    "VendorControlAdapter",
    "LogitechControlAdapter",
    "MchoseControlAdapter",
    "RazerControlAdapter",
    "SteelSeriesControlAdapter",
    "CorsairControlAdapter",
    "HyperxControlAdapter",
    "AsusRogControlAdapter",
    "CompxControlAdapter",
]
