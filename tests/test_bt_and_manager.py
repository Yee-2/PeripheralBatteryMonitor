"""Tests for device classification, Bluetooth PnP merging, deduplication, sleep-hold, and alerts."""

from __future__ import annotations

from datetime import datetime

from src.backends.bt_pnp import (
    BtPnpRecord,
    clean_bt_device_name,
    extract_bt_mac,
    merge_bt_pnp_records,
)
from src.brands import classify_device, detect_brand
from src.core.monitor import DeviceStateManager, merge_backend_devices
from src.models import BatteryStatus, ConnectionType, DeviceCategory, DeviceInfo


def test_device_classification_and_brands() -> None:
    # MCHOSE Jet75-II has both keyboard MI_00 (1,6) and macro mouse MI_02 (1,2)
    cat_jet = classify_device(
        "Jet75-II",
        hid_usages=[(0, 0x0001, 0x0006), (2, 0x0001, 0x0002), (2, 0x0001, 0x0006)],
    )
    assert cat_jet == DeviceCategory.KEYBOARD
    assert detect_brand(vid=0x41E4, manufacturer="MCHOSE", product_name="Jet75-II") == "MCHOSE"

    # Logitech PRO X Wireless mouse
    assert classify_device("PRO X Wireless", hid_usages=[(0, 0x0001, 0x0002)]) == DeviceCategory.MOUSE
    assert detect_brand(vid=0x046D, product_name="PRO X Wireless") == "Logitech"

    # MCHOSE V9 PRO headset (C-Media IC string overridden by product brand)
    assert classify_device("MCHOSE V9 PRO") == DeviceCategory.HEADSET
    assert detect_brand(vid=0x291D, manufacturer="C-Media Electronics Inc", product_name="MCHOSE V9 PRO") == "MCHOSE"


def test_bluetooth_pnp_mac_extraction_and_merging() -> None:
    assert extract_bt_mac(r"BTHENUM\DEV_AABBCCDDEEFF\8&1234") == "AABBCCDDEEFF"
    assert clean_bt_device_name("Sony WH-1000XM5 Hands-Free AG Audio") == "Sony WH-1000XM5"

    records = [
        BtPnpRecord(
            instance_id=r"BTHENUM\DEV_112233445566\8&1",
            friendly_name="WH-1000XM5",
            is_connected=True,
            bt_cod=0x240404,
        ),
        BtPnpRecord(
            instance_id=r"BTHENUM\{0000111E-0000-1000-8000-00805F9B34FB}_VID&0001054C_PID&0DF0\8&2&112233445566_C00000000",
            friendly_name="WH-1000XM5 Hands-Free AG Audio",
            device_class="MEDIA",
            is_connected=True,
            battery_percent=70,
            bt_address="11:22:33:44:55:66",
        ),
    ]
    devs = merge_bt_pnp_records(records)
    assert len(devs) == 1
    d = devs[0]
    assert d.name == "WH-1000XM5"
    assert d.brand == "Sony"
    assert d.category == DeviceCategory.HEADSET
    assert d.battery_percent == 70
    assert d.connection == ConnectionType.BLUETOOTH
    assert d.bt_address == "11:22:33:44:55:66"


def test_cross_backend_dedup_prefers_richest_protocol() -> None:
    pnp = DeviceInfo(
        device_id="bt:AABBCCDDEEFF",
        name="MX Master 3S",
        brand="Logitech",
        category=DeviceCategory.MOUSE,
        connection=ConnectionType.BLUETOOTH,
        battery_percent=60,
        status=BatteryStatus.DISCHARGING,
        protocol="Windows 蓝牙 PnP",
        bt_address="AA:BB:CC:DD:EE:FF",
    )
    ble = DeviceInfo(
        device_id="bt:AABBCCDDEEFF",
        name="MX Master 3S",
        brand="Logitech",
        category=DeviceCategory.MOUSE,
        connection=ConnectionType.BLUETOOTH,
        battery_percent=65,
        status=BatteryStatus.DISCHARGING,
        protocol="BLE GATT (0x180F)",
        bt_address="AA:BB:CC:DD:EE:FF",
    )
    merged = merge_backend_devices([pnp], [ble], [])
    assert len(merged) == 1
    assert merged[0].battery_percent == 65
    assert merged[0].protocol == "BLE GATT (0x180F)"


def test_sleep_hold_unplug_and_low_battery_alerts() -> None:
    mgr = DeviceStateManager(sleep_hold_seconds=180.0, notify_cooldown_seconds=1800.0)
    mouse = DeviceInfo(
        device_id="usb:DONGLE1:slot1",
        name="PRO X Wireless",
        brand="Logitech",
        category=DeviceCategory.MOUSE,
        connection=ConnectionType.WIRELESS_24G,
        battery_percent=18,
        status=BatteryStatus.DISCHARGING,
        extra={"container_key": "DONGLE1"},
        last_updated=datetime.now(),
    )

    # First poll: online
    res1 = mgr.reconcile([mouse], present_containers={"DONGLE1"}, now_monotonic=100.0)
    assert len(res1) == 1 and res1[0].status == BatteryStatus.DISCHARGING

    # Alert triggers on first low reading <= 20%
    alerts1 = mgr.check_low_battery_alerts(res1, enabled=True, threshold=20, now_monotonic=100.0)
    assert len(alerts1) == 1

    # Cooldown suppresses repeated 18% alert at 200s
    alerts2 = mgr.check_low_battery_alerts(res1, enabled=True, threshold=20, now_monotonic=200.0)
    assert len(alerts2) == 0

    # Drop >= 10% (down to 8%) breaks cooldown and alerts immediately
    mouse_drop = DeviceInfo(
        device_id="usb:DONGLE1:slot1",
        name="PRO X Wireless",
        brand="Logitech",
        category=DeviceCategory.MOUSE,
        connection=ConnectionType.WIRELESS_24G,
        battery_percent=8,
        status=BatteryStatus.DISCHARGING,
        extra={"container_key": "DONGLE1"},
    )
    res_drop = mgr.reconcile([mouse_drop], present_containers={"DONGLE1"}, now_monotonic=250.0)
    alerts3 = mgr.check_low_battery_alerts(res_drop, enabled=True, threshold=20, now_monotonic=250.0)
    assert len(alerts3) == 1

    # Mouse sleeps while dongle DONGLE1 stays plugged in -> held as SLEEPING for up to 180s
    res_sleep = mgr.reconcile([], present_containers={"DONGLE1"}, now_monotonic=310.0)
    assert len(res_sleep) == 1
    assert res_sleep[0].status == BatteryStatus.SLEEPING
    assert res_sleep[0].battery_percent == 8

    # Dongle unplugged -> removed immediately
    res_unplug = mgr.reconcile([], present_containers=set(), now_monotonic=320.0)
    assert len(res_unplug) == 0
