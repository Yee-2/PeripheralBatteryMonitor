"""v3.2.0 Round 2 main window faithfully mirroring PBM-UI-v32 design draft."""

from __future__ import annotations

from datetime import datetime
from typing import Callable, Optional

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QCloseEvent, QResizeEvent
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from src.config import AppConfig
from src.controls.models import ControlResult, DeviceParam
from src.core.history import BatteryHistoryStore
from src.models import BatteryStatus, DeviceCategory, DeviceInfo
from src.ui.control_panel import DeviceControlPanel
from src.ui.device_card import DeviceCard
from src.ui.icons import create_app_icon, create_app_pixmap, render_ui_icon, render_ui_pixmap
from src.ui.theme import get_palette
from src.ui.widgets_animated import AnimatedToast, AnimatedToggleSwitch


class MainWindow(QMainWindow):
    """Minimal Indigo-Blue peripheral battery monitor dashboard."""

    refresh_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    floating_pet_toggled = pyqtSignal(bool)
    theme_toggle_requested = pyqtSignal()
    pin_toggled = pyqtSignal(str, bool)
    favorite_toggled = pyqtSignal(str, bool)
    hide_device_requested = pyqtSignal(str)
    move_device_requested = pyqtSignal(str, int)
    rename_device_requested = pyqtSignal(str, str)
    reset_device_name_requested = pyqtSignal(str)
    change_icon_requested = pyqtSignal(str, str)
    reset_icon_requested = pyqtSignal(str)
    device_threshold_changed = pyqtSignal(str, int)
    param_apply_requested = pyqtSignal(object, str, object)
    params_save_requested = pyqtSignal(object, dict)
    reload_params_requested = pyqtSignal(object)
    minimized_to_tray = pyqtSignal()
    window_shown = pyqtSignal()
    window_visibility_changed = pyqtSignal(bool)

    def __init__(
        self,
        config: AppConfig,
        history_store: Optional[BatteryHistoryStore] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._history_store = history_store
        self._devices: list[DeviceInfo] = []
        self._cards: dict[str, DeviceCard] = {}
        self._known_ids: set[str] = set()
        self._selected_id: Optional[str] = None
        self._active_filter: Optional[DeviceCategory] = None
        self._search_query: str = ""
        self._empty_card: Optional[QFrame] = None
        self._force_quit = False
        self._shown_tray_hint = False
        self._is_scanning = False
        self._pending_after_save: Optional[Callable[[], None]] = None

        self.setWindowTitle("外设电量监控 · Peripheral Battery Monitor v3.2.0")
        self.setWindowIcon(create_app_icon())
        self.resize(1040, 680)
        self.setMinimumSize(860, 580)

        self._build_ui()
        self._refresh_toolbar_icons()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Minimal Full-Width Top Bar (mirrors PBM-UI-v32) ──
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_bar.setFixedHeight(52)
        tl = QHBoxLayout(top_bar)
        tl.setContentsMargins(18, 6, 12, 6)
        tl.setSpacing(8)

        logo = QLabel()
        logo.setPixmap(create_app_pixmap(28))
        logo.setFixedSize(28, 28)
        tl.addWidget(logo)

        title_lbl = QLabel("外设电量")
        title_lbl.setObjectName("AppTitle")
        tl.addWidget(title_lbl)

        self._subtitle_lbl = QLabel("")
        self._subtitle_lbl.setObjectName("SubtitleLabel")
        self._subtitle_lbl.setVisible(False)
        tl.addStretch()

        # Minimal top-right actions: Refresh | Settings | More (•••)
        self._refresh_btn = QPushButton("")
        self._refresh_btn.setProperty("btnRole", "icon")
        self._refresh_btn.setFixedSize(40, 40)
        self._refresh_btn.setIconSize(QSize(16, 16))
        self._refresh_btn.setToolTip("立即刷新所有设备")
        self._refresh_btn.clicked.connect(self.refresh_requested.emit)
        tl.addWidget(self._refresh_btn)

        self._settings_btn = QPushButton("")
        self._settings_btn.setProperty("btnRole", "icon")
        self._settings_btn.setFixedSize(40, 40)
        self._settings_btn.setIconSize(QSize(16, 16))
        self._settings_btn.setToolTip("设置与设备诊断")
        self._settings_btn.clicked.connect(self.settings_requested.emit)
        tl.addWidget(self._settings_btn)

        self._more_btn = QPushButton("")
        self._more_btn.setProperty("btnRole", "icon")
        self._more_btn.setFixedSize(40, 40)
        self._more_btn.setIconSize(QSize(16, 16))
        self._more_btn.setToolTip("更多操作（主题 / 搜索 / 托盘）")
        self._more_btn.clicked.connect(self._show_more_menu)
        tl.addWidget(self._more_btn)

        # Compatibility icon handles kept hidden & properly sized (40x40, 16x16)
        self._theme_btn = QPushButton("")
        self._theme_btn.setProperty("btnRole", "icon")
        self._theme_btn.setFixedSize(40, 40)
        self._theme_btn.setIconSize(QSize(16, 16))
        self._theme_btn.setVisible(False)
        self._theme_btn.clicked.connect(self.theme_toggle_requested.emit)

        self._hide_btn = QPushButton("")
        self._hide_btn.setProperty("btnRole", "icon")
        self._hide_btn.setFixedSize(40, 40)
        self._hide_btn.setIconSize(QSize(16, 16))
        self._hide_btn.setVisible(False)
        self._hide_btn.clicked.connect(self.hide_to_tray)

        self._pet_btn = QPushButton("")
        self._pet_btn.setProperty("btnRole", "icon")
        self._pet_btn.setCheckable(True)
        self._pet_btn.setChecked(self._config.floating_pet_enabled)
        self._pet_btn.setFixedSize(40, 40)
        self._pet_btn.setIconSize(QSize(16, 16))
        self._pet_btn.setVisible(False)
        self._pet_btn.clicked.connect(self.floating_pet_toggled.emit)

        root.addWidget(top_bar)

        # ── Body Splitter: Clean Sidebar | Open Main Pane ──
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setChildrenCollapsible(False)

        # Left Sidebar (#EEF0FA light / #141729 dark)
        sidebar = QFrame()
        sidebar.setObjectName("SidebarPane")
        sidebar.setMinimumWidth(248)
        sidebar.setMaximumWidth(360)
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(14, 18, 14, 0)
        sl.setSpacing(10)

        my_dev_lbl = QLabel("我的设备")
        my_dev_lbl.setProperty("role", "sidebarTitle")
        my_dev_lbl.setContentsMargins(6, 0, 0, 4)
        sl.addWidget(my_dev_lbl)

        # Subtle hidden-by-default filter & search (shown when > 4 devices or via ••• menu)
        self._filter_track = QFrame()
        self._filter_track.setObjectName("FilterTrack")
        filter_row = QHBoxLayout(self._filter_track)
        filter_row.setContentsMargins(3, 3, 3, 3)
        filter_row.setSpacing(2)
        self._filter_buttons: dict[Optional[DeviceCategory], QPushButton] = {}
        for cat, label in (
            (None, "全部"),
            (DeviceCategory.MOUSE, "鼠标"),
            (DeviceCategory.HEADSET, "耳机"),
            (DeviceCategory.KEYBOARD, "键盘"),
        ):
            btn = QPushButton(label)
            btn.setProperty("filterTab", True)
            btn.setCheckable(True)
            btn.setChecked(cat is None)
            btn.clicked.connect(lambda _chk, c=cat: self._set_filter(c))
            filter_row.addWidget(btn)
            self._filter_buttons[cat] = btn
        self._filter_track.setVisible(False)
        sl.addWidget(self._filter_track)

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("搜索设备名称、品牌或协议...")
        self._search_input.setClearButtonEnabled(True)
        self._search_input.setFixedHeight(32)
        self._search_input.textChanged.connect(self._on_search_changed)
        self._search_input.setVisible(False)
        sl.addWidget(self._search_input)

        # Scrollable clean device rows
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._cards_host = QWidget()
        self._cards_layout = QVBoxLayout(self._cards_host)
        self._cards_layout.setContentsMargins(0, 2, 2, 8)
        self._cards_layout.setSpacing(4)
        self._cards_layout.addStretch()
        scroll.setWidget(self._cards_host)
        sl.addWidget(scroll, stretch=1)

        # Bottom-left Pet Dock Row: [cat icon] 桌宠  ...  [Sliding Toggle Switch]
        pet_dock = QFrame()
        pet_dock.setObjectName("PetDockRow")
        pdl = QHBoxLayout(pet_dock)
        pdl.setContentsMargins(8, 14, 8, 16)
        pdl.setSpacing(10)

        self._pet_dock_ico = QLabel()
        self._pet_dock_ico.setFixedSize(22, 22)
        pdl.addWidget(self._pet_dock_ico)

        pet_lbl = QLabel("桌宠")
        pet_lbl.setStyleSheet("font-size: 14px; font-weight: 700;")
        pdl.addWidget(pet_lbl)
        pdl.addStretch()

        self._pet_switch = AnimatedToggleSwitch()
        self._pet_switch.set_theme(self._config.theme == "dark")
        self._pet_switch.setCheckedNoAnim(self._config.floating_pet_enabled)
        self._pet_switch.setToolTip("开启/关闭白瓷猫桌面宠物")
        self._pet_switch.toggled.connect(self._on_pet_switch_toggled)
        pdl.addWidget(self._pet_switch)
        sl.addWidget(pet_dock)

        # Right Open Main Pane (#FFFFFF light / #191C32 dark)
        main_pane = QFrame()
        main_pane.setObjectName("MainPane")
        ml = QVBoxLayout(main_pane)
        ml.setContentsMargins(32, 20, 32, 0)
        ml.setSpacing(0)

        self._control_panel = DeviceControlPanel(self._config, history_store=self._history_store)
        self._control_panel.param_apply_requested.connect(self.param_apply_requested.emit)
        self._control_panel.params_save_requested.connect(self.params_save_requested.emit)
        self._control_panel.reload_params_requested.connect(self._on_panel_reload_requested)
        self._control_panel.pin_toggled.connect(self.pin_toggled.emit)
        self._control_panel.rename_requested.connect(self._prompt_rename)
        self._control_panel.change_icon_requested.connect(self._prompt_change_icon)
        self._control_panel.reset_icon_requested.connect(self.reset_icon_requested.emit)
        self._control_panel.device_threshold_changed.connect(self.device_threshold_changed.emit)
        ml.addWidget(self._control_panel, stretch=1)

        splitter.addWidget(sidebar)
        splitter.addWidget(main_pane)
        splitter.setSizes([272, 768])
        root.addWidget(splitter, stretch=1)

        self._toast = AnimatedToast(central)
        central.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        central.setFocus()

    def _on_pet_switch_toggled(self, checked: bool) -> None:
        self._pet_btn.blockSignals(True)
        self._pet_btn.setChecked(checked)
        self._pet_btn.blockSignals(False)
        self.floating_pet_toggled.emit(checked)

    def _show_more_menu(self) -> None:
        pal = get_palette(self._config.theme)
        ic_col = pal["text_secondary"]
        menu = QMenu(self)

        theme_act = QAction(
            render_ui_icon("theme_light" if self._config.theme == "dark" else "theme_dark", 14, ic_col),
            "切换为浅色主题" if self._config.theme == "dark" else "切换为深色主题",
            menu,
        )
        theme_act.triggered.connect(self.theme_toggle_requested.emit)
        menu.addAction(theme_act)

        search_shown = self._search_input.isVisible()
        filter_act = QAction(
            render_ui_icon("search", 14, ic_col),
            "隐藏搜索与筛选栏" if search_shown else "显示搜索与筛选栏",
            menu,
        )
        filter_act.triggered.connect(self._toggle_sidebar_tools)
        menu.addAction(filter_act)

        menu.addSeparator()
        hide_act = QAction(render_ui_icon("tray_hide", 14, ic_col), "隐藏到系统托盘", menu)
        hide_act.triggered.connect(self.hide_to_tray)
        menu.addAction(hide_act)

        menu.exec(self._more_btn.mapToGlobal(self._more_btn.rect().bottomLeft()))

    def _toggle_sidebar_tools(self) -> None:
        nxt = not self._search_input.isVisible()
        self._search_input.setVisible(nxt)
        self._filter_track.setVisible(nxt)
        if nxt:
            self._search_input.setFocus()

    def _refresh_toolbar_icons(self) -> None:
        pal = get_palette(self._config.theme)
        ic_sec = pal["text_secondary"]
        is_dark = self._config.theme == "dark"
        self._refresh_btn.setIcon(render_ui_icon("refresh", 16, ic_sec))
        self._settings_btn.setIcon(render_ui_icon("settings", 16, ic_sec))
        self._more_btn.setIcon(render_ui_icon("more", 16, ic_sec))
        self._theme_btn.setIcon(render_ui_icon("theme_light" if is_dark else "theme_dark", 16, ic_sec))
        self._hide_btn.setIcon(render_ui_icon("tray_hide", 16, ic_sec))
        self._pet_btn.setIcon(render_ui_icon("pet", 16, pal["accent"] if self._config.floating_pet_enabled else ic_sec))
        self._pet_dock_ico.setPixmap(render_ui_pixmap("pet", 20, pal["text"] if not is_dark else pal["text_secondary"]))
        self._pet_switch.set_theme(is_dark)

    def _on_search_changed(self, text: str) -> None:
        self._search_query = text.strip().lower()
        self._render_cards()

    def _set_filter(self, category: Optional[DeviceCategory]) -> None:
        self._active_filter = category
        for cat, btn in self._filter_buttons.items():
            btn.setChecked(cat == category)
        self._render_cards()

    def set_scanning(self, scanning: bool) -> None:
        self._is_scanning = scanning
        self._refresh_btn.setEnabled(not scanning)

    def update_config(self, config: AppConfig) -> None:
        self._config = config
        self._pet_btn.blockSignals(True)
        self._pet_btn.setChecked(config.floating_pet_enabled)
        self._pet_btn.blockSignals(False)
        self._pet_switch.setCheckedNoAnim(config.floating_pet_enabled)
        self._control_panel.update_config(config)
        self._refresh_toolbar_icons()
        self._render_cards()

    def update_devices(self, devices: list[DeviceInfo], updated_at: datetime) -> None:
        self._devices = list(devices)
        self.set_scanning(False)
        visible = self._visible_devices()
        # Automatically reveal filter pills only when user has many (> 4) devices
        if len(visible) > 4 and not self._filter_track.isVisible():
            self._filter_track.setVisible(True)
        self._subtitle_lbl.setText(f"已识别 {len(visible)} 台外设 · {updated_at.strftime('%H:%M:%S')}")

        visible_ids = [d.device_id for d in visible]
        if self._selected_id not in visible_ids:
            self._selected_id = visible_ids[0] if visible_ids else None

        self._render_cards()
        selected_dev = next((d for d in visible if d.device_id == self._selected_id), None)
        self._control_panel.set_device(selected_dev, force_reload=False)

    def set_device_params(self, device_id: str, params: list[DeviceParam]) -> None:
        self._control_panel.set_params(device_id, params)

    def on_params_batch_applied(self, device_id: str, results: list[ControlResult]) -> None:
        self._control_panel.on_batch_applied(device_id, results)
        all_ok = all(r.ok for r in results) if results else True
        if self._pending_after_save is not None:
            cb = self._pending_after_save
            self._pending_after_save = None
            if all_ok:
                cb()

    def show_control_result(self, result: ControlResult) -> None:
        self._toast.show_message(result.message, ok=result.ok)

    def show_toast(self, message: str, ok: bool = True) -> None:
        self._toast.show_message(message, ok=ok)

    def has_unsaved_changes(self) -> bool:
        return self._control_panel.has_unsaved_changes()

    def confirm_unsaved_before(self, action_callback: Callable[[], None]) -> None:
        if not self._control_panel.has_unsaved_changes():
            action_callback()
            return
        dirty_cnt = len(self._control_panel.dirty_changes())
        box = QMessageBox(self)
        box.setWindowTitle("有未保存的设备参数")
        box.setIcon(QMessageBox.Icon.Question)
        box.setText(f"当前设备还有 {dirty_cnt} 项已修改参数尚未保存应用。")
        box.setInformativeText("是否先保存并应用更改？")
        save_btn = box.addButton("保存并继续", QMessageBox.ButtonRole.AcceptRole)
        discard_btn = box.addButton("放弃更改", QMessageBox.ButtonRole.DestructiveRole)
        cancel_btn = box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked is cancel_btn or clicked is None:
            return
        if clicked is discard_btn:
            self._control_panel.discard_changes()
            action_callback()
            return
        if clicked is save_btn:
            self._pending_after_save = action_callback
            self._control_panel.save_changes()

    def select_device_and_show(self, device_id: str) -> None:
        self.show_and_activate()
        if self._selected_id == device_id:
            return
        self.confirm_unsaved_before(lambda: self._switch_to_device(device_id))

    def _switch_to_device(self, device_id: str) -> None:
        dev = next((d for d in self._devices if d.device_id == device_id), None)
        if dev is None:
            return
        if self._active_filter is not None and dev.category != self._active_filter:
            self._set_filter(None)
        self._selected_id = device_id
        for did, card in self._cards.items():
            card.set_selected_state(did == device_id)
        self._control_panel.set_device(dev, force_reload=False)

    def _visible_devices(self) -> list[DeviceInfo]:
        hidden = set(self._config.hidden_device_ids)
        items = [d for d in self._devices if d.device_id not in hidden]
        if not self._config.show_wired_without_battery:
            items = [
                d
                for d in items
                if not (d.battery_percent is None and d.status == BatteryStatus.WIRED_POWER)
            ]
        fav_set = set(self._config.favorite_device_ids)
        order_map = {did: idx for idx, did in enumerate(self._config.device_order)}
        items.sort(
            key=lambda d: (
                0 if d.device_id in fav_set else 1,
                order_map.get(d.device_id, 10000),
            )
        )
        return items

    def _remove_empty_card(self) -> None:
        if self._empty_card is not None:
            self._cards_layout.removeWidget(self._empty_card)
            self._empty_card.deleteLater()
            self._empty_card = None

    def _ensure_tail_stretch(self) -> None:
        for i in range(self._cards_layout.count() - 1, -1, -1):
            item = self._cards_layout.itemAt(i)
            if item is not None and item.widget() is None:
                self._cards_layout.takeAt(i)
        self._cards_layout.addStretch()

    def _render_cards(self) -> None:
        visible = self._visible_devices()
        counts = {
            None: len(visible),
            DeviceCategory.MOUSE: sum(1 for d in visible if d.category == DeviceCategory.MOUSE),
            DeviceCategory.HEADSET: sum(1 for d in visible if d.category == DeviceCategory.HEADSET),
            DeviceCategory.KEYBOARD: sum(1 for d in visible if d.category == DeviceCategory.KEYBOARD),
        }
        labels = {
            None: "全部",
            DeviceCategory.MOUSE: "鼠标",
            DeviceCategory.HEADSET: "耳机",
            DeviceCategory.KEYBOARD: "键盘",
        }
        for cat, btn in self._filter_buttons.items():
            btn.setText(f"{labels[cat]} {counts[cat]}")

        filtered = (
            visible
            if self._active_filter is None
            else [d for d in visible if d.category == self._active_filter]
        )
        if self._search_query:
            q = self._search_query
            filtered = [
                d
                for d in filtered
                if q in self._config.custom_names.get(d.device_id, d.name).lower()
                or q in d.name.lower()
                or q in d.brand.lower()
                or q in (d.protocol or "").lower()
            ]

        if not filtered:
            for did, card in list(self._cards.items()):
                self._cards_layout.removeWidget(card)
                card.deleteLater()
                self._cards.pop(did, None)
            if self._empty_card is None:
                empty = QFrame()
                empty.setObjectName("EmptyCard")
                el = QVBoxLayout(empty)
                el.setContentsMargins(16, 28, 16, 28)
                el.setSpacing(6)
                t1 = QLabel("未找到匹配外设")
                t1.setAlignment(Qt.AlignmentFlag.AlignCenter)
                t1.setStyleSheet("font-size: 13.5px; font-weight: 700;")
                t2 = QLabel("请确认设备已开启或接收器已插入。")
                t2.setAlignment(Qt.AlignmentFlag.AlignCenter)
                t2.setWordWrap(True)
                t2.setProperty("role", "muted")
                el.addWidget(t1)
                el.addWidget(t2)
                self._empty_card = empty
                self._cards_layout.insertWidget(0, empty)
            self._ensure_tail_stretch()
            return

        self._remove_empty_card()
        target_ids = [d.device_id for d in filtered]
        target_set = set(target_ids)
        for did in list(self._cards.keys()):
            if did not in target_set:
                card = self._cards.pop(did)
                self._cards_layout.removeWidget(card)
                card.deleteLater()

        for idx, dev in enumerate(filtered):
            display_name = self._config.custom_names.get(dev.device_id, dev.name)
            custom_ico = self._config.custom_icons.get(dev.device_id, "")
            is_pinned = (
                self._config.tray_mode == "pinned"
                and self._config.pinned_device_id == dev.device_id
            )
            is_favorite = dev.device_id in self._config.favorite_device_ids
            low_thresh = int(
                self._config.device_low_thresholds.get(
                    dev.device_id, self._config.low_battery_threshold
                )
            )
            is_selected = dev.device_id == self._selected_id

            existing = self._cards.get(dev.device_id)
            if existing is not None:
                existing.update_device(
                    dev,
                    display_name=display_name,
                    custom_icon_path=custom_ico,
                    is_pinned=is_pinned,
                    is_favorite=is_favorite,
                    is_selected=is_selected,
                    low_threshold=low_thresh,
                    theme=self._config.theme,
                    initial=False,
                )
                cur_idx = self._cards_layout.indexOf(existing)
                if cur_idx != idx:
                    self._cards_layout.removeWidget(existing)
                    self._cards_layout.insertWidget(idx, existing)
            else:
                is_new = dev.device_id not in self._known_ids
                card = DeviceCard(
                    dev,
                    display_name=display_name,
                    custom_icon_path=custom_ico,
                    is_pinned=is_pinned,
                    is_favorite=is_favorite,
                    is_selected=is_selected,
                    low_threshold=low_thresh,
                    theme=self._config.theme,
                    animate_entrance=is_new,
                    entrance_delay_ms=min(idx * 35, 160),
                )
                card.selected.connect(self._on_card_selected)
                card.pin_toggled.connect(self.pin_toggled.emit)
                card.favorite_toggled.connect(self.favorite_toggled.emit)
                card.hide_requested.connect(self.hide_device_requested.emit)
                card.move_requested.connect(self.move_device_requested.emit)
                card.rename_requested.connect(self._prompt_rename)
                card.reset_name_requested.connect(self.reset_device_name_requested.emit)
                card.change_icon_requested.connect(self._prompt_change_icon)
                card.reset_icon_requested.connect(self.reset_icon_requested.emit)
                self._cards[dev.device_id] = card
                self._cards_layout.insertWidget(idx, card)

        self._known_ids.update(target_set)
        self._ensure_tail_stretch()

    def _on_card_selected(self, device_id: str) -> None:
        if device_id == self._selected_id:
            return
        self.confirm_unsaved_before(lambda: self._switch_to_device(device_id))

    def _on_panel_reload_requested(self, device: DeviceInfo) -> None:
        if self._control_panel.has_unsaved_changes():
            self.confirm_unsaved_before(self._control_panel.begin_reload)
            return
        self.reload_params_requested.emit(device)

    def _prompt_rename(self, device_id: str, current_name: str) -> None:
        new_name, ok = QInputDialog.getText(
            self,
            "重命名设备别名",
            "请输入自定义设备显示名称：",
            text=current_name,
        )
        if ok and new_name.strip():
            self.rename_device_requested.emit(device_id, new_name.strip())

    def _prompt_change_icon(self, device_id: str) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择设备自定义图标图片",
            "",
            "图片文件 (*.png *.jpg *.jpeg *.webp *.bmp *.ico)",
        )
        if path:
            self.change_icon_requested.emit(device_id, path)

    def hide_to_tray(self) -> None:
        self.hide()
        if not self._shown_tray_hint:
            self._shown_tray_hint = True
            self.minimized_to_tray.emit()

    def show_and_activate(self) -> None:
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def toggle_visibility(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.show_and_activate()

    def prepare_force_quit(self) -> None:
        self._force_quit = True

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_toast") and self._toast.isVisible():
            self._toast._reposition()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.window_shown.emit()
        self.window_visibility_changed.emit(True)

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self.window_visibility_changed.emit(False)

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._force_quit and self._config.close_to_tray:
            event.ignore()
            self.hide_to_tray()
            return
        super().closeEvent(event)
