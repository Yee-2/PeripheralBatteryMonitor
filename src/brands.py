"""Brand lookup database and smart peripheral classifier."""

from __future__ import annotations

import re
from typing import Iterable, Optional

from src.models import DeviceCategory

# Comprehensive USB Vendor ID -> Brand name table (60+ peripheral brands)
VID_TO_BRAND: dict[int, str] = {
    0x046D: "Logitech",
    0x1532: "Razer",
    0x1B1C: "Corsair",
    0x1038: "SteelSeries",
    0x0951: "HyperX",
    0x03F0: "HP / HyperX",
    0x0B05: "ASUS ROG",
    0x05AC: "Apple",
    0x004C: "Apple",
    0x045E: "Microsoft",
    0x054C: "Sony",
    0x291D: "MCHOSE",
    0x3837: "MCHOSE",
    0x41E4: "MCHOSE",
    0x3554: "VGN / ATK / Lamzu",
    0x373B: "ATK / VXE",
    0x248A: "CompX / VXE",
    0x3710: "Pulsar / CompX",
    0x3434: "Keychron",
    0x24AE: "Rapoo",
    0x260D: "Dareu",
    0x0C45: "Ajazz / Sonix",
    0x258A: "Glorious / SinoWealth",
    0x3151: "Yunzii / Royal Kludge",
    0x320F: "Akko / MonsGeek",
    0x31E3: "Wooting",
    0x1AF3: "Zowie",
    0x2516: "Cooler Master",
    0x1E7D: "Roccat",
    0x1395: "Sennheiser / EPOS",
    0x0B0E: "Jabra",
    0x2D99: "Edifier",
    0x05A7: "Bose",
    0x0ECB: "JBL",
    0x413C: "Dell / Alienware",
    0x187C: "Alienware",
    0x17EF: "Lenovo",
    0x2717: "Xiaomi",
    0x12D1: "Huawei",
    0x04E8: "Samsung",
    0x0075: "Samsung",
    0x057E: "Nintendo",
    0x0F0D: "HORI",
    0x2DC8: "8BitDo",
    0x2207: "FiiO",
    0x2972: "FiiO",
    0x2FC6: "Keychron / Lemokey",
    0x15D9: "Generic USB",
    0x1A2C: "China Resource Semico",
    0x1A86: "Nuvoton / WCH",
    0x04D9: "Holtek / Ducky",
    0x04B4: "Cypress / Razer",
    0x04F2: "Chicony",
    0x062A: "MosArt",
    0x093A: "PixArt",
    0x1BCF: "Sunplus",
    0x1EA7: "SHARKOON",
    0x25A7: "Areson / Royal Kludge",
    0x2F68: "Ducky",
    0x3367: "Endgame Gear",
    0x333E: "Finalmouse",
    0x361D: "Finalmouse",
    0x3353: "G-Wolves",
    0x2E8A: "Raspberry Pi",
    0x047F: "Plantronics / Poly",
    0x1235: "Focusrite",
    0x096E: "Feitian",
    0x2A7A: "Beken",
    0x0A12: "CSR Bluetooth",
    0x8087: "Intel",
    0x1915: "Nordic Semiconductor",
    0x0D8C: "C-Media",
    0x0D62: "Darfon",
    0x0C76: "JMTek",
    0x30FA: "Instant Micro",
    0x3496: "Audeze",
    0x1209: "QMK / VIA",
    0xFEED: "QMK",
    0x594D: "Kysona / Attack Shark",
    0x1D57: "Xenta / Delux",
}

# Known Bluetooth SIG Company IDs or keyword overrides in product/manufacturer strings
NAME_BRAND_KEYWORDS: list[tuple[str, str]] = [
    ("logitech", "Logitech"),
    ("logi ", "Logitech"),
    ("mx master", "Logitech"),
    ("mx anywhere", "Logitech"),
    ("mx keys", "Logitech"),
    ("lightspeed", "Logitech"),
    ("razer", "Razer"),
    ("deathadder", "Razer"),
    ("basilisk", "Razer"),
    ("blackshark", "Razer"),
    ("blackwidow", "Razer"),
    ("corsair", "Corsair"),
    ("virtuoso", "Corsair"),
    ("steelseries", "SteelSeries"),
    ("arctis", "SteelSeries"),
    ("aerox", "SteelSeries"),
    ("hyperx", "HyperX"),
    ("mchose", "MCHOSE"),
    ("jet75", "MCHOSE"),
    ("asus", "ASUS ROG"),
    ("rog ", "ASUS ROG"),
    ("harpe ace", "ASUS ROG"),
    ("gladius", "ASUS ROG"),
    ("azoth", "ASUS ROG"),
    ("airpods", "Apple"),
    ("beats", "Beats / Apple"),
    ("magic mouse", "Apple"),
    ("magic keyboard", "Apple"),
    ("apple", "Apple"),
    ("sony", "Sony"),
    ("wh-1000", "Sony"),
    ("wf-1000", "Sony"),
    ("pulse 3d", "Sony"),
    ("inzone", "Sony"),
    ("dualsense", "Sony"),
    ("bose", "Bose"),
    ("quietcomfort", "Bose"),
    ("jbl", "JBL"),
    ("sennheiser", "Sennheiser / EPOS"),
    ("epos", "Sennheiser / EPOS"),
    ("jabra", "Jabra"),
    ("edifier", "Edifier"),
    ("漫步者", "Edifier"),
    ("keychron", "Keychron"),
    ("lemokey", "Keychron"),
    ("vgn", "VGN"),
    ("vxe", "VXE"),
    ("atk", "ATK"),
    ("zaopin", "Zaopin"),
    ("darmoshark", "Darmoshark"),
    ("attack shark", "Attack Shark"),
    ("rapoo", "Rapoo"),
    ("雷柏", "Rapoo"),
    ("dareu", "Dareu"),
    ("达尔优", "Dareu"),
    ("akko", "Akko"),
    ("monsgeek", "MonsGeek"),
    ("aula", "AULA"),
    ("狼蛛", "AULA"),
    ("ajazz", "Ajazz"),
    ("黑爵", "Ajazz"),
    ("royal kludge", "Royal Kludge"),
    ("wooting", "Wooting"),
    ("pulsar", "Pulsar"),
    ("lamzu", "Lamzu"),
    ("finalmouse", "Finalmouse"),
    ("endgame gear", "Endgame Gear"),
    ("glorious", "Glorious"),
    ("zowie", "Zowie"),
    ("xiaomi", "Xiaomi"),
    ("redmi", "Xiaomi"),
    ("huawei", "Huawei"),
    ("freebuds", "Huawei"),
    ("samsung", "Samsung"),
    ("galaxy buds", "Samsung"),
    ("microsoft", "Microsoft"),
    ("surface", "Microsoft"),
    ("xbox", "Microsoft"),
    ("lenovo", "Lenovo"),
    ("thinkpad", "Lenovo"),
    ("dell", "Dell"),
    ("alienware", "Alienware"),
    ("8bitdo", "8BitDo"),
    ("nintendo", "Nintendo"),
    ("audeze", "Audeze"),
    ("fiio", "FiiO"),
    ("audio-technica", "Audio-Technica"),
    ("marshall", "Marshall"),
    ("shokz", "Shokz"),
    ("anker", "Anker / Soundcore"),
    ("soundcore", "Anker / Soundcore"),
    ("baseus", "Baseus"),
    ("ugreen", "UGREEN"),
]

SUPPORTED_BRANDS_SUMMARY: list[dict[str, str]] = [
    {"brand": "Logitech 罗技", "protocols": "HID++ 2.0 / 1.0 (LIGHTSPEED / Bolt / Unifying / 蓝牙 / 有线)"},
    {"brand": "Razer 雷蛇", "protocols": "Razer 90-Byte HID / HyperSpeed / 蓝牙 / 有线"},
    {"brand": "MCHOSE 迈从", "protocols": "M-HUB (V9 Pro / X9) / CompX 2.4G / 有线"},
    {"brand": "SteelSeries 赛睿", "protocols": "Arctis / Nova HID 协议 / Aerox 蓝牙"},
    {"brand": "Corsair 海盗船", "protocols": "Corsair VOID & Bragi HID 协议 / Slipstream"},
    {"brand": "HyperX 极度未知", "protocols": "Cloud Flight / Cloud II / Cloud Alpha / Cloud III HID"},
    {"brand": "ASUS ROG 华硕", "protocols": "ROG Omni / 无线鼠标键盘 HID 协议 / 蓝牙"},
    {"brand": "VGN / VXE / ATK / 达尔优 / 雷柏 / 迈从鼠标", "protocols": "CompX CX52850 / Nordic 2.4G 17-Byte HID"},
    {"brand": "Keychron / Akko / Wooting / 客制化键盘", "protocols": "标准 HID 电池报告 / 蓝牙 GATT / 有线识别"},
    {"brand": "Sony / Bose / JBL / Apple / 华为 / 小米 / 漫步者", "protocols": "Windows 蓝牙 HFP / BLE GATT 0x180F / PULSE 3D"},
]

_HEADSET_RE = re.compile(
    r"(headset|headphone|earphone|earbud|airpods|freebuds|freeclip|galaxy buds|"
    r"\bbuds\b|arctis|cloud\s*(ii|iii|2|3|flight|alpha|stinger|mix)|"
    r"blackshark|kraken|barracuda|nari|virtuoso|\bvoid\b|\bhs\d{2}\b|"
    r"pulse\s*3d|inzone|wh-?\d{3,4}|wf-?\d{3,4}|quietcomfort|\bqc\d{2}\b|"
    r"momentum|zone\s*(wireless|vibe|750)|\bv9\s*pro\b|\bx9\b|g435|g533|g535|g733|g933|g935|"
    r"astro\s*a\d+|maxwell|ear\s*\(|耳机|耳麦|头戴)",
    re.IGNORECASE,
)

_KEYBOARD_RE = re.compile(
    r"(keyboard|\bkbd\b|jet\s*75|keychron|lemokey|wooting|blackwidow|deathstalker|"
    r"huntsman|ornata|mx\s*keys|mx\s*mechanical|\bg91[35]\b|\bg71[35]\b|\bg815\b|"
    r"pro\s*x\s*(60|tkl)|k380|k480|k780|k860|apex\s*(pro|3|5|7|9)|\bk(55|60|65|70|83|95|100)\b|"
    r"azoth|falchion|claymore|strix\s*scope|akko|monsgeek|drunkdeer|melgeek|rainy\s*75|"
    r"crush\s*80|bridge\s*75|hi75|rk\d{2,3}|anne\s*pro|hhkb|filco|leopold|ducky|"
    r"magic\s*keyboard|tkl|磁轴|机械键盘|键盘)",
    re.IGNORECASE,
)

_MOUSE_RE = re.compile(
    r"(mouse|\bmice\b|pro\s*x\s*(superlight|wireless)|superlight|\bgpw\b|\bg\d0\d\b|"
    r"mx\s*(master|anywhere|vertical)|lift\s*vertical|viper|deathadder|basilisk|"
    r"orochi|cobra|\bnaga\b|aerox|rival|sensei|harpe\s*ace|gladius|keris|chakram|"
    r"dragonfly|\bf1\s*(pro|max|moba)\b|\br1\s*(pro|se)\b|atlantis|thorn|sora|maya|"
    r"op1|xm2|xlite|magic\s*mouse|trackpad|trackball|鼠标|游戏鼠)",
    re.IGNORECASE,
)


def detect_brand(
    vid: Optional[int] = None,
    manufacturer: str = "",
    product_name: str = "",
) -> str:
    """Resolve human-friendly peripheral brand from product name, manufacturer, and USB VID."""
    combined = f"{product_name} {manufacturer}".strip().lower()
    for kw, brand in NAME_BRAND_KEYWORDS:
        if kw in combined:
            return brand

    if vid is not None and vid in VID_TO_BRAND:
        return VID_TO_BRAND[vid]

    clean_mfr = manufacturer.strip()
    if clean_mfr and clean_mfr.lower() not in {"generic", "standard system devices", "microsoft", "(standard keyboards)"}:
        # Ignore generic IC vendor strings when possible
        if "c-media" in clean_mfr.lower() and "mchose" in product_name.lower():
            return "MCHOSE"
        return clean_mfr

    return "未知品牌"


def classify_device(
    name: str,
    bt_cod: Optional[int] = None,
    hid_usages: Optional[Iterable[tuple[Optional[int], int, int]]] = None,
    has_audio: bool = False,
    protocol_hint: Optional[DeviceCategory] = None,
) -> DeviceCategory:
    """Classify peripheral into Mouse, Headset, Keyboard, or Other."""
    if protocol_hint is not None and protocol_hint != DeviceCategory.OTHER:
        return protocol_hint

    low_name = (name or "").strip().lower()

    # Audio devices & Headset keywords before generic HID check
    if has_audio:
        return DeviceCategory.HEADSET

    if bt_cod is not None and bt_cod > 0:
        major_class = (bt_cod >> 8) & 0x1F
        if major_class == 0x04:  # Audio/Video
            return DeviceCategory.HEADSET

    if _HEADSET_RE.search(low_name):
        return DeviceCategory.HEADSET

    if _KEYBOARD_RE.search(low_name):
        return DeviceCategory.KEYBOARD

    if _MOUSE_RE.search(low_name):
        return DeviceCategory.MOUSE

    # Check Bluetooth CoD Peripheral minor class (major == 0x05)
    if bt_cod is not None and bt_cod > 0:
        major_class = (bt_cod >> 8) & 0x1F
        if major_class == 0x05:
            minor_bits = (bt_cod >> 6) & 0x03
            if minor_bits == 0x01:
                return DeviceCategory.KEYBOARD
            if minor_bits == 0x02:
                return DeviceCategory.MOUSE

    # Check HID Usages ordered by interface number (MI_00 first so keyboard with macro mouse stays keyboard)
    if hid_usages:
        sorted_usages = sorted(
            hid_usages,
            key=lambda item: (item[0] if item[0] is not None else 999, item[1], item[2]),
        )
        # Check MI_00 / lowest interface first
        first_if = sorted_usages[0][0]
        primary_usages = [(up, u) for ifn, up, u in sorted_usages if ifn == first_if]
        if (0x0001, 0x0006) in primary_usages:
            return DeviceCategory.KEYBOARD
        if (0x0001, 0x0002) in primary_usages:
            return DeviceCategory.MOUSE

        all_pairs = {(up, u) for _, up, u in sorted_usages}
        if (0x0001, 0x0006) in all_pairs:
            return DeviceCategory.KEYBOARD
        if (0x0001, 0x0002) in all_pairs:
            return DeviceCategory.MOUSE

    return DeviceCategory.OTHER
