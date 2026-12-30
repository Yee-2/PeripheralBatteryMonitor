"""BLE GATT Battery Service (0x180F / 0x2A19) backend via WinRT."""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime
from typing import Optional

from src.backends.base import BatteryBackend
from src.brands import classify_device, detect_brand
from src.models import BatteryStatus, ConnectionType, DeviceInfo

BATTERY_SERVICE_UUID = uuid.UUID("0000180f-0000-1000-8000-00805f9b34fb")
BATTERY_LEVEL_CHAR_UUID = uuid.UUID("00002a19-0000-1000-8000-00805f9b34fb")
DEVICE_INFO_SERVICE_UUID = uuid.UUID("0000180a-0000-1000-8000-00805f9b34fb")
MANUFACTURER_NAME_CHAR_UUID = uuid.UUID("00002a29-0000-1000-8000-00805f9b34fb")
FIRMWARE_REV_CHAR_UUID = uuid.UUID("00002a26-0000-1000-8000-00805f9b34fb")
PNP_ID_CHAR_UUID = uuid.UUID("00002a50-0000-1000-8000-00805f9b34fb")


class _BleFailureTracker:
    """Exponential backoff per BLE device ID so unresponsive devices do not stall polling."""

    def __init__(self, base_sec: float = 30.0, max_sec: float = 300.0) -> None:
        self._base_sec = base_sec
        self._max_sec = max_sec
        self._state: dict[str, tuple[int, float]] = {}  # id -> (failures, next_retry_mono)

    def should_skip(self, dev_id: str, now_mono: Optional[float] = None) -> bool:
        entry = self._state.get(dev_id)
        if entry is None:
            return False
        _, next_retry = entry
        now = now_mono if now_mono is not None else time.monotonic()
        return now < next_retry

    def record_failure(self, dev_id: str, now_mono: Optional[float] = None) -> None:
        now = now_mono if now_mono is not None else time.monotonic()
        fails = self._state.get(dev_id, (0, 0.0))[0] + 1
        delay = min(self._max_sec, self._base_sec * (2 ** min(fails - 1, 4)))
        self._state[dev_id] = (fails, now + delay)

    def record_success(self, dev_id: str) -> None:
        self._state.pop(dev_id, None)

    def prune_missing(self, active_ids: set[str]) -> None:
        for dev_id in list(self._state.keys()):
            if dev_id not in active_ids:
                self._state.pop(dev_id, None)

BLE_CONNECTED_AQS = (
    'System.Devices.Aep.ProtocolId:="{bb7bb05e-5972-42b5-94fc-76eaa7084d49}" '
    "AND System.Devices.Aep.IsConnected:=System.StructuredQueryType.Boolean#True"
)


def _ibuffer_to_bytes(ibuf) -> bytes:
    from winrt.windows.storage.streams import DataReader

    if ibuf is None or getattr(ibuf, "length", 0) == 0:
        return b""
    reader = DataReader.from_buffer(ibuf)
    try:
        n = reader.unconsumed_buffer_length
        if n <= 0:
            return b""
        data = bytearray(n)
        reader.read_bytes(data)
        return bytes(data)
    finally:
        try:
            reader.close()
        except Exception:
            pass


async def _read_gatt_char_bytes(
    ble_dev,
    service_uuid: uuid.UUID,
    char_uuid: uuid.UUID,
    *,
    prefer_uncached: bool = True,
    timeout_sec: float = 3.0,
) -> Optional[bytes]:
    from winrt.windows.devices.bluetooth import BluetoothCacheMode
    from winrt.windows.devices.bluetooth.genericattributeprofile import (
        GattCommunicationStatus,
    )

    modes = (
        [BluetoothCacheMode.UNCACHED, BluetoothCacheMode.CACHED]
        if prefer_uncached
        else [BluetoothCacheMode.CACHED]
    )

    for mode in modes:
        try:
            srv_res = await asyncio.wait_for(
                ble_dev.get_gatt_services_for_uuid_with_cache_mode_async(
                    service_uuid, mode
                ),
                timeout=timeout_sec,
            )
            if srv_res.status != GattCommunicationStatus.SUCCESS or len(srv_res.services) == 0:
                continue

            for service in srv_res.services:
                try:
                    chr_res = await asyncio.wait_for(
                        service.get_characteristics_for_uuid_with_cache_mode_async(
                            char_uuid, mode
                        ),
                        timeout=timeout_sec,
                    )
                    if (
                        chr_res.status != GattCommunicationStatus.SUCCESS
                        or len(chr_res.characteristics) == 0
                    ):
                        continue
                    char = chr_res.characteristics[0]
                    val_res = await asyncio.wait_for(
                        char.read_value_with_cache_mode_async(mode),
                        timeout=timeout_sec,
                    )
                    if val_res.status == GattCommunicationStatus.SUCCESS and val_res.value:
                        raw = _ibuffer_to_bytes(val_res.value)
                        if raw:
                            return raw
                finally:
                    try:
                        service.close()
                    except Exception:
                        pass
        except Exception:
            continue
    return None


async def _scan_ble_async(backoff: Optional[_BleFailureTracker] = None) -> list[DeviceInfo]:
    from winrt.windows.devices.bluetooth import BluetoothLEDevice
    from winrt.windows.devices.enumeration import DeviceInformation

    dev_infos = await asyncio.wait_for(
        DeviceInformation.find_all_async_aqs_filter(BLE_CONNECTED_AQS),
        timeout=4.0,
    )
    results: list[DeviceInfo] = []
    seen_ids: set[str] = set()
    now = datetime.now()

    for info in dev_infos:
        info_id = getattr(info, "id", "")
        seen_ids.add(info_id)
        if backoff is not None and backoff.should_skip(info_id):
            continue
        ble_dev = None
        try:
            ble_dev = await asyncio.wait_for(
                BluetoothLEDevice.from_id_async(info_id),
                timeout=3.0,
            )
            if ble_dev is None:
                if backoff is not None:
                    backoff.record_failure(info_id)
                continue

            bat_raw = await _read_gatt_char_bytes(
                ble_dev,
                BATTERY_SERVICE_UUID,
                BATTERY_LEVEL_CHAR_UUID,
                prefer_uncached=True,
                timeout_sec=3.0,
            )
            if not bat_raw:
                if backoff is not None:
                    backoff.record_failure(info_id)
                continue
            battery = int(bat_raw[0])
            if not (0 <= battery <= 100):
                continue

            name = (getattr(ble_dev, "name", "") or getattr(info, "name", "") or "").strip()
            if not name:
                name = "BLE 外设"

            manufacturer = ""
            mfr_raw = await _read_gatt_char_bytes(
                ble_dev,
                DEVICE_INFO_SERVICE_UUID,
                MANUFACTURER_NAME_CHAR_UUID,
                prefer_uncached=False,
                timeout_sec=1.5,
            )
            if mfr_raw:
                manufacturer = mfr_raw.decode("utf-8", errors="ignore").rstrip("\x00").strip()

            fw_version = ""
            fw_raw = await _read_gatt_char_bytes(
                ble_dev,
                DEVICE_INFO_SERVICE_UUID,
                FIRMWARE_REV_CHAR_UUID,
                prefer_uncached=False,
                timeout_sec=1.2,
            )
            if fw_raw:
                fw_version = fw_raw.decode("utf-8", errors="ignore").rstrip("\x00").strip()

            vid: Optional[int] = None
            pid: Optional[int] = None
            pnp_raw = await _read_gatt_char_bytes(
                ble_dev,
                DEVICE_INFO_SERVICE_UUID,
                PNP_ID_CHAR_UUID,
                prefer_uncached=False,
                timeout_sec=1.5,
            )
            if pnp_raw and len(pnp_raw) >= 5:
                vid = int.from_bytes(pnp_raw[1:3], "little")
                pid = int.from_bytes(pnp_raw[3:5], "little")

            addr_int = int(getattr(ble_dev, "bluetooth_address", 0) or 0)
            mac_hex = f"{addr_int:012X}" if addr_int else ""
            formatted_mac = (
                ":".join(mac_hex[i : i + 2] for i in range(0, 12, 2))
                if mac_hex
                else None
            )

            brand = detect_brand(vid=vid, manufacturer=manufacturer, product_name=name)
            category = classify_device(name=name)
            status = BatteryStatus.FULL if battery == 100 else BatteryStatus.DISCHARGING
            extra: dict[str, object] = {}
            if fw_version:
                extra["firmware_version"] = fw_version

            if backoff is not None:
                backoff.record_success(info_id)

            results.append(
                DeviceInfo(
                    device_id=f"bt:{mac_hex}" if mac_hex else f"ble:{info_id}",
                    name=name,
                    brand=brand,
                    category=category,
                    connection=ConnectionType.BLUETOOTH,
                    battery_percent=battery,
                    status=status,
                    protocol="BLE GATT (0x180F)",
                    vid=vid,
                    pid=pid,
                    bt_address=formatted_mac,
                    is_online=True,
                    last_updated=now,
                    extra=extra,
                )
            )
        except Exception:
            if backoff is not None:
                backoff.record_failure(info_id)
            continue
        finally:
            if ble_dev is not None:
                try:
                    ble_dev.close()
                except Exception:
                    pass

    if backoff is not None:
        backoff.prune_missing(seen_ids)
    return results


class BleGattBackend(BatteryBackend):
    """Queries connected BLE devices via GATT Battery Service (0x180F / 0x2A19)."""

    name = "ble_gatt"

    def __init__(self) -> None:
        self._backoff = _BleFailureTracker()

    def scan(self) -> list[DeviceInfo]:
        try:
            return asyncio.run(_scan_ble_async(self._backoff))
        except RuntimeError:
            # In case an event loop is already running on this thread
            loop = asyncio.new_event_loop()
            try:
                return loop.run_until_complete(_scan_ble_async(self._backoff))
            finally:
                loop.close()
        except Exception:
            return []
