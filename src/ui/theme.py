"""v3.2.0 Indigo-Blue Fluent Light & Deep Indigo Dark themes with crisp hierarchy and semantic palettes."""

from __future__ import annotations

DARK_PALETTE: dict[str, str] = {
    "bg": "#0F1120",
    "surface": "#141729",
    "card": "#191C32",
    "card_hover": "#202440",
    "card_selected": "#26294D",
    "elevated": "#202440",
    "input": "#121526",
    "border": "#2A2F50",
    "border_strong": "#3B426E",
    "accent": "#6D6CFF",
    "accent_solid": "#4645EB",
    "text": "#F1F3FF",
    "text_secondary": "#CBD0E8",
    "text_muted": "#969DC0",
    "text_dim": "#6D7496",
    "success": "#42F1BB",
    "warning": "#FFDA68",
    "danger": "#FF776C",
    "art_bg": "#131628",
}

LIGHT_PALETTE: dict[str, str] = {
    "bg": "#EEF0FA",
    "surface": "#FFFFFF",
    "card": "#FFFFFF",
    "card_hover": "#F3F4FC",
    "card_selected": "#E5E5FA",
    "elevated": "#F5F6FC",
    "input": "#FFFFFF",
    "border": "#E0E3F0",
    "border_strong": "#C7CCE3",
    "accent": "#4645EB",
    "accent_solid": "#2D2AE6",
    "text": "#1A1D33",
    "text_secondary": "#3D4260",
    "text_muted": "#636988",
    "text_dim": "#888EAE",
    "success": "#16A36E",
    "warning": "#D9820B",
    "danger": "#DC4C42",
    "art_bg": "#F2F3FB",
}


def get_palette(theme: str = "light") -> dict[str, str]:
    return DARK_PALETTE if theme == "dark" else LIGHT_PALETTE


DARK_QSS = """
QWidget {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    color: #F1F3FF;
    background-color: transparent;
}
QMainWindow, QDialog, QMessageBox {
    background-color: #0F1120;
}
QWidget#SidebarPane, QFrame#SidebarPane {
    background-color: #141729;
    border-right: 1px solid #252A48;
}
QWidget#MainPane, QFrame#MainPane {
    background-color: #191C32;
}
QFrame#TopBar {
    background-color: #191C32;
    border-bottom: 1px solid #252A48;
}
QFrame#PetDockCard {
    background-color: #1D213B;
    border: 1px solid #2E345A;
    border-radius: 13px;
}
QFrame#PetDockCard:hover {
    border-color: #6D6CFF;
}
QLabel {
    background-color: transparent;
}
QLabel[role="muted"] {
    color: #969DC0;
    font-size: 11.5px;
}
QLabel[role="hint"] {
    color: #969DC0;
    font-size: 11px;
}
QLabel[role="sectionTitle"] {
    color: #8E90FF;
    font-size: 13px;
    font-weight: 700;
}
QLabel[role="sidebarTitle"] {
    color: #F1F3FF;
    font-size: 15px;
    font-weight: 700;
}
QLabel[role="paramLabel"] {
    color: #F1F3FF;
    font-size: 12.5px;
    font-weight: 600;
}
QLabel[role="valueLabel"] {
    color: #8E90FF;
    font-size: 13px;
    font-weight: 700;
}
QLabel[role="valueLabel"][dirty="true"] {
    color: #FFDA68;
}
QLabel[role="dirtyBadge"] {
    background-color: rgba(255, 218, 104, 0.14);
    color: #FFDA68;
    border: 1px solid rgba(255, 218, 104, 0.42);
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 700;
}
QLabel[role="readonlyHintBadge"] {
    background-color: rgba(150, 157, 192, 0.12);
    color: #969DC0;
    border: 1px solid rgba(150, 157, 192, 0.25);
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 600;
}
QLabel[role="summaryItem"] {
    color: #CBD0E8;
    font-size: 11.5px;
    font-weight: 600;
}
QLabel[badge="brand"] {
    background-color: rgba(42, 47, 80, 0.72);
    color: #CBD0E8;
    border: 1px solid #3B426E;
    border-radius: 6px;
    padding: 1px 8px;
    font-size: 10.5px;
    font-weight: 600;
}
QLabel[badge="category"] {
    background-color: rgba(42, 47, 80, 0.42);
    color: #B4BAE0;
    border: 1px solid rgba(59, 66, 110, 0.55);
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10.5px;
    font-weight: 500;
}
QLabel#DeviceArtBox {
    background-color: #131628;
    border: 1px solid #2A2F50;
    border-radius: 14px;
}
QLabel#AppTitle {
    font-size: 16px;
    font-weight: 700;
    color: #F4F5FF;
}
QLabel#SubtitleLabel {
    font-size: 11px;
    color: #969DC0;
}
QFrame#SummaryPill {
    background-color: #141729;
    border: 1px solid #2A2F50;
    border-radius: 10px;
}
QFrame#FilterTrack, QFrame#SegmentedGroup {
    background-color: #121526;
    border: 1px solid #2A2F50;
    border-radius: 11px;
}

/* 5-tier button hierarchy */
QPushButton {
    background-color: #202440;
    color: #E8EAFA;
    border: 1px solid #333960;
    border-radius: 10px;
    padding: 6px 13px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #282D50;
    border-color: #6D6CFF;
    color: #FFFFFF;
}
QPushButton:pressed {
    background-color: #181B32;
}
QPushButton:disabled {
    background-color: #16192C;
    color: #6D7496;
    border-color: #242945;
}
QPushButton:focus {
    border-color: #8E90FF;
}
QPushButton#PrimaryButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #4645EB, stop:1 #6362F7);
    color: #FFFFFF;
    border: 1px solid rgba(162, 164, 255, 0.42);
    border-radius: 11px;
    min-height: 40px;
    padding: 0 15px;
    font-weight: 700;
}
QPushButton#PrimaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #5453F2, stop:1 #7473FF);
    border-color: #A6A7FF;
}
QPushButton#PrimaryButton:pressed {
    background-color: #3634D1;
}
QPushButton#PrimaryButton:focus {
    border-color: #C4C5FF;
}
QPushButton#PrimaryButton:disabled {
    background: #1C2038;
    color: #6D7496;
    border: 1px solid #2A2F50;
}
QPushButton[btnRole="secondary"] {
    background-color: #202440;
    color: #E2E5F8;
    border: 1px solid #32385E;
    border-radius: 11px;
    min-height: 40px;
    padding: 0 14px;
}
QPushButton[btnRole="secondary"]:hover {
    background-color: #282D4E;
    border-color: #6D6CFF;
    color: #FFFFFF;
}
QPushButton[btnRole="secondary"]:disabled {
    background-color: #16192C;
    color: #6D7496;
    border-color: #242945;
}
QPushButton[btnRole="secondary"]:pressed {
    background-color: #171A2F;
}
QPushButton[btnRole="secondary"]:focus {
    border-color: #8E90FF;
}
QPushButton[btnRole="ghost"] {
    background-color: transparent;
    color: #CBD0E8;
    border: 1px solid transparent;
    border-radius: 11px;
    padding: 0 12px;
}
QPushButton[btnRole="icon"] {
    background-color: rgba(32, 36, 64, 0.55);
    color: #CBD0E8;
    border: 1px solid transparent;
    border-radius: 11px;
    min-width: 40px;
    min-height: 40px;
    padding: 0;
}
QPushButton[btnRole="ghost"]:hover, QPushButton[btnRole="icon"]:hover {
    background-color: #262B4E;
    border-color: #6D6CFF;
    color: #FFFFFF;
}
QPushButton[btnRole="ghost"]:pressed, QPushButton[btnRole="icon"]:pressed {
    background-color: #1E223E;
}
QPushButton[btnRole="ghost"]:focus, QPushButton[btnRole="icon"]:focus {
    border-color: #8E90FF;
}
QPushButton[btnRole="icon"]:disabled {
    background-color: transparent;
    border-color: transparent;
    color: #6D7496;
}
QPushButton[btnRole="ghost"]:checked, QPushButton[btnRole="icon"]:checked {
    background-color: rgba(109, 108, 255, 0.24);
    border-color: #6D6CFF;
    color: #B6B7FF;
}
QPushButton[filterTab="true"] {
    background-color: transparent;
    color: #969DC0;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 8px;
    font-size: 11.5px;
    font-weight: 600;
}
QPushButton[filterTab="true"]:hover {
    color: #F1F3FF;
    background-color: rgba(109, 108, 255, 0.14);
}
QPushButton[filterTab="true"]:checked {
    background-color: #4645EB;
    color: #FFFFFF;
    border-color: rgba(162, 164, 255, 0.45);
}
QPushButton[segmented="true"] {
    background-color: transparent;
    color: #969DC0;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton[segmented="true"]:hover {
    color: #F4F5FF;
    background-color: rgba(109, 108, 255, 0.14);
}
QPushButton[segmented="true"]:checked {
    background-color: #4645EB;
    color: #FFFFFF;
    border-color: rgba(162, 164, 255, 0.42);
}
QPushButton[presetChip="true"] {
    background-color: #141729;
    color: #969DC0;
    border: 1px solid #2D3356;
    border-radius: 8px;
    padding: 3px 10px;
    font-size: 11px;
}
QPushButton[presetChip="true"]:hover {
    border-color: #6D6CFF;
    color: #F4F5FF;
    background-color: #202440;
}
QPushButton[presetChip="true"][activePreset="true"] {
    background-color: rgba(109, 108, 255, 0.22);
    border-color: #6D6CFF;
    color: #C2C3FF;
}
QPushButton#PinButton {
    background-color: rgba(20, 23, 41, 0.65);
    border: 1px solid #2F355A;
    border-radius: 9px;
    padding: 4px 10px;
    font-size: 11.5px;
    color: #969DC0;
}
QPushButton#PinButton:hover {
    border-color: #6D6CFF;
    color: #F4F5FF;
    background-color: #222645;
}
QPushButton#PinButton:checked {
    background-color: rgba(109, 108, 255, 0.22);
    border-color: #6D6CFF;
    color: #C2C3FF;
}
QPushButton#DangerButton {
    background-color: rgba(255, 119, 108, 0.14);
    color: #FF8E85;
    border: 1px solid rgba(255, 119, 108, 0.42);
    border-radius: 10px;
}
QPushButton#DangerButton:hover {
    background-color: #DC4C42;
    color: #FFFFFF;
}

/* Modern Stepper */
QFrame#ModernStepper {
    background-color: #121526;
    border: 1px solid #32385E;
    border-radius: 9px;
}
QFrame#ModernStepper:hover {
    border-color: #6D6CFF;
}
QLabel#StepperText {
    color: #F1F3FF;
    font-size: 12px;
    font-weight: 700;
    padding: 0 8px;
}
QPushButton#StepperBtn {
    background-color: #202440;
    border: none;
    border-radius: 6px;
    padding: 0;
}
QPushButton#StepperBtn:hover {
    background-color: #2E345A;
}
QPushButton#StepperBtn:pressed {
    background-color: #4645EB;
}
QPushButton#StepperBtn:disabled {
    background-color: transparent;
}

QFrame#DetailHeaderCard, QFrame#HeroDeviceCard, QFrame#ControlSection, QFrame#SettingCard {
    background-color: #1D213B;
    border: 1px solid #2A2F50;
    border-radius: 14px;
}
QFrame#SubTabBar {
    border-bottom: 1px solid #2A2F50;
}
QFrame#KpiCard {
    background-color: #141729;
    border: 1px solid #2A2F50;
    border-radius: 11px;
}
QLabel[role="kpiLabel"] {
    color: #969DC0;
    font-size: 10.5px;
    font-weight: 500;
}
QLabel[role="kpiValue"] {
    color: #F1F3FF;
    font-size: 14px;
    font-weight: 700;
}
QPushButton[subTab="true"] {
    background-color: transparent;
    color: #969DC0;
    border: none;
    border-bottom: 2.5px solid transparent;
    border-radius: 0px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton[subTab="true"]:hover {
    color: #E8EAFA;
}
QPushButton[subTab="true"]:checked {
    color: #8E90FF;
    border-bottom: 2.5px solid #6D6CFF;
}
QFrame#SettingCard:hover {
    border-color: #3E4572;
    background-color: #222645;
}
QFrame#ParamRow {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
}
QFrame#ParamRow[dirty="true"] {
    background-color: rgba(109, 108, 255, 0.10);
    border: 1px solid rgba(109, 108, 255, 0.45);
    border-radius: 10px;
}
QFrame#StickyActionFooter {
    background-color: #202442;
    border: 1px solid #3B4270;
    border-radius: 13px;
}
QFrame#StickyActionFooter[dirty="true"] {
    background-color: #24284B;
    border: 1px solid #6D6CFF;
}
QFrame#EmptyCard {
    background-color: #16192E;
    border: 1px dashed #32385E;
    border-radius: 14px;
}
QFrame#ToastBanner {
    background-color: rgba(20, 23, 41, 245);
    border: 1px solid #6D6CFF;
    border-radius: 18px;
}
QSlider::groove:horizontal {
    border: none;
    height: 6px;
    background: #121526;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4645EB, stop:1 #7877FF);
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 2.5px solid #6D6CFF;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}
QSlider::handle:horizontal:hover {
    background: #6D6CFF;
    border-color: #FFFFFF;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 4px 0;
}
QScrollBar::handle:vertical {
    background: #333960;
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #4B5387;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
QTabWidget::pane {
    border: 1px solid #2A2F50;
    border-radius: 12px;
    background-color: #141729;
    padding: 8px;
    margin-top: 6px;
}
QTabBar::tab {
    background-color: #191C32;
    color: #969DC0;
    border: 1px solid #2A2F50;
    padding: 7px 14px;
    margin-right: 6px;
    border-radius: 9px;
    font-weight: 600;
}
QTabBar::tab:hover {
    color: #F1F3FF;
    border-color: #6D6CFF;
}
QTabBar::tab:selected {
    background-color: #4645EB;
    color: #FFFFFF;
    border-color: #6D6CFF;
}
QComboBox {
    background-color: #121526;
    color: #F1F3FF;
    border: 1px solid #32385E;
    border-radius: 9px;
    padding: 6px 32px 6px 12px;
    font-size: 12px;
    font-weight: 600;
    min-height: 20px;
}
QComboBox:hover {
    border-color: #6D6CFF;
}
QComboBox::drop-down {
    border: none;
    width: 28px;
    background: transparent;
}
QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}
QComboBox QAbstractItemView {
    background-color: #141729;
    color: #F1F3FF;
    border: 1px solid #32385E;
    border-radius: 9px;
    padding: 4px;
    outline: 0;
    selection-background-color: rgba(109, 108, 255, 0.24);
    selection-color: #FFFFFF;
}
QComboBox QAbstractItemView::item {
    min-height: 30px;
    padding: 4px 10px;
    border-radius: 7px;
    color: #E2E5F8;
    background-color: transparent;
}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {
    background-color: rgba(109, 108, 255, 0.24);
    color: #FFFFFF;
}
QTextEdit, QPlainTextEdit, QLineEdit {
    background-color: #121526;
    color: #F1F3FF;
    border: 1px solid #2E345A;
    border-radius: 9px;
    padding: 6px 10px;
}
QLineEdit:focus {
    border-color: #6D6CFF;
}
QTableWidget {
    background-color: #141729;
    alternate-background-color: #1A1E36;
    border: 1px solid #2A2F50;
    border-radius: 10px;
    gridline-color: #242945;
}
QHeaderView::section {
    background-color: #202440;
    color: #CBD0E8;
    border: none;
    padding: 7px 10px;
    font-weight: 600;
}
QMenu {
    background-color: #141729;
    color: #F1F3FF;
    border: 1px solid #32385E;
    border-radius: 10px;
    padding: 5px;
}
QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #4645EB;
    color: #FFFFFF;
}
QToolTip {
    background-color: #141729;
    color: #F4F5FF;
    border: 1px solid #3B426E;
    border-radius: 7px;
    padding: 4px 8px;
}
"""

LIGHT_QSS = """
QWidget {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    color: #1A1D33;
    background-color: transparent;
}
QMainWindow, QDialog, QMessageBox {
    background-color: #EEF0FA;
}
QWidget#SidebarPane, QFrame#SidebarPane {
    background-color: #EEF0FA;
    border-right: 1px solid #DFE2F0;
}
QWidget#MainPane, QFrame#MainPane {
    background-color: #FFFFFF;
}
QFrame#TopBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #EAECF6;
}
QFrame#PetDockCard {
    background-color: #FFFFFF;
    border: 1px solid #DFE2F0;
    border-radius: 13px;
}
QFrame#PetDockCard:hover {
    border-color: #4645EB;
}
QLabel {
    background-color: transparent;
}
QLabel[role="muted"] {
    color: #636988;
    font-size: 11.5px;
}
QLabel[role="hint"] {
    color: #636988;
    font-size: 11px;
}
QLabel[role="sectionTitle"] {
    color: #3633E2;
    font-size: 13px;
    font-weight: 700;
}
QLabel[role="sidebarTitle"] {
    color: #1A1D33;
    font-size: 15px;
    font-weight: 700;
}
QLabel[role="paramLabel"] {
    color: #1A1D33;
    font-size: 12.5px;
    font-weight: 600;
}
QLabel[role="valueLabel"] {
    color: #3633E2;
    font-size: 13px;
    font-weight: 700;
}
QLabel[role="valueLabel"][dirty="true"] {
    color: #B45309;
}
QLabel[role="dirtyBadge"] {
    background-color: rgba(70, 69, 235, 0.10);
    color: #3633E2;
    border: 1px solid rgba(70, 69, 235, 0.36);
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 700;
}
QLabel[role="readonlyHintBadge"] {
    background-color: #F2F3FB;
    color: #636988;
    border: 1px solid #DCE0F0;
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 600;
}
QLabel[role="summaryItem"] {
    color: #3D4260;
    font-size: 11.5px;
    font-weight: 600;
}
QLabel[badge="brand"] {
    background-color: #F3F4FC;
    color: #3D4260;
    border: 1px solid #DCE0F0;
    border-radius: 6px;
    padding: 1px 8px;
    font-size: 10.5px;
    font-weight: 600;
}
QLabel[badge="category"] {
    background-color: #F4F5FB;
    color: #636988;
    border: 1px solid #E5E8F5;
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10.5px;
    font-weight: 500;
}
QLabel#DeviceArtBox {
    background-color: #F4F5FC;
    border: 1px solid #E4E7F4;
    border-radius: 14px;
}
QLabel#AppTitle {
    font-size: 16px;
    font-weight: 700;
    color: #1A1D33;
}
QLabel#SubtitleLabel {
    font-size: 11px;
    color: #636988;
}
QFrame#SummaryPill {
    background-color: #F4F5FC;
    border: 1px solid #E2E5F3;
    border-radius: 10px;
}
QFrame#FilterTrack, QFrame#SegmentedGroup {
    background-color: #E4E6F5;
    border: 1px solid #D5D9EE;
    border-radius: 11px;
}

/* 5-tier button hierarchy */
QPushButton {
    background-color: #FFFFFF;
    color: #2A2E48;
    border: 1px solid #D5D9EC;
    border-radius: 10px;
    padding: 6px 13px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #F4F5FD;
    border-color: #4645EB;
    color: #3633E2;
}
QPushButton:pressed {
    background-color: #E5E5FA;
}
QPushButton:disabled {
    background-color: #F3F4FA;
    color: #9AA0BA;
    border-color: #E2E5F1;
}
QPushButton:focus {
    border-color: #4645EB;
}
QPushButton#PrimaryButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2D2AE6, stop:1 #4C4BF2);
    color: #FFFFFF;
    border: 1px solid #2D2AE6;
    border-radius: 11px;
    min-height: 40px;
    padding: 0 15px;
    font-weight: 700;
}
QPushButton#PrimaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #3835F0, stop:1 #5B5BF7);
}
QPushButton#PrimaryButton:pressed {
    background-color: #221FC4;
}
QPushButton#PrimaryButton:focus {
    border-color: #A2A4FF;
}
QPushButton#PrimaryButton:disabled {
    background: #E4E6F4;
    color: #9AA0BA;
    border: 1px solid #D5D9EC;
}
QPushButton[btnRole="secondary"] {
    background-color: #FFFFFF;
    color: #2A2E48;
    border: 1px solid #D5D9EC;
    border-radius: 11px;
    min-height: 40px;
    padding: 0 14px;
}
QPushButton[btnRole="secondary"]:hover {
    background-color: #F2F3FC;
    border-color: #4645EB;
    color: #3633E2;
}
QPushButton[btnRole="secondary"]:disabled {
    background-color: #F3F4FA;
    color: #9AA0BA;
    border-color: #E2E5F1;
}
QPushButton[btnRole="secondary"]:pressed {
    background-color: #E5E5FA;
}
QPushButton[btnRole="secondary"]:focus {
    border-color: #4645EB;
}
QPushButton[btnRole="ghost"] {
    background-color: transparent;
    color: #3D4260;
    border: 1px solid transparent;
    border-radius: 11px;
    padding: 0 12px;
}
QPushButton[btnRole="icon"] {
    background-color: #F4F5FC;
    color: #3D4260;
    border: 1px solid transparent;
    border-radius: 11px;
    min-width: 40px;
    min-height: 40px;
    padding: 0;
}
QPushButton[btnRole="ghost"]:hover, QPushButton[btnRole="icon"]:hover {
    background-color: #E5E5FA;
    border-color: #4645EB;
    color: #3633E2;
}
QPushButton[btnRole="ghost"]:pressed, QPushButton[btnRole="icon"]:pressed {
    background-color: #D9DAFA;
}
QPushButton[btnRole="ghost"]:focus, QPushButton[btnRole="icon"]:focus {
    border-color: #4645EB;
}
QPushButton[btnRole="icon"]:disabled {
    background-color: transparent;
    border-color: transparent;
    color: #9AA0BA;
}
QPushButton[btnRole="ghost"]:checked, QPushButton[btnRole="icon"]:checked {
    background-color: #E5E5FA;
    border-color: #4645EB;
    color: #3633E2;
}
QPushButton[filterTab="true"] {
    background-color: transparent;
    color: #636988;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 8px;
    font-size: 11.5px;
    font-weight: 600;
}
QPushButton[filterTab="true"]:hover {
    color: #1A1D33;
    background-color: rgba(255, 255, 255, 0.65);
}
QPushButton[filterTab="true"]:checked {
    background-color: #FFFFFF;
    color: #3633E2;
    border-color: #D5D9EE;
}
QPushButton[segmented="true"] {
    background-color: transparent;
    color: #4C5270;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton[segmented="true"]:hover {
    color: #1A1D33;
    background-color: rgba(255, 255, 255, 0.72);
}
QPushButton[segmented="true"]:checked {
    background-color: #4645EB;
    color: #FFFFFF;
    border-color: #3633E2;
}
QPushButton[presetChip="true"] {
    background-color: #F6F7FC;
    color: #3D4260;
    border: 1px solid #D8DCF0;
    border-radius: 8px;
    padding: 3px 10px;
    font-size: 11px;
}
QPushButton[presetChip="true"]:hover {
    border-color: #4645EB;
    color: #3633E2;
    background-color: #EFEFFE;
}
QPushButton[presetChip="true"][activePreset="true"] {
    background-color: #E5E5FA;
    border-color: #4645EB;
    color: #3633E2;
}
QPushButton#PinButton {
    background-color: #F4F5FC;
    border: 1px solid #D5D9EC;
    border-radius: 9px;
    padding: 4px 10px;
    font-size: 11.5px;
    color: #4C5270;
}
QPushButton#PinButton:hover {
    border-color: #4645EB;
    color: #3633E2;
    background-color: #EFEFFE;
}
QPushButton#PinButton:checked {
    background-color: #E5E5FA;
    border-color: #4645EB;
    color: #3633E2;
}
QPushButton#DangerButton {
    background-color: rgba(220, 76, 66, 0.08);
    color: #DC4C42;
    border: 1px solid rgba(220, 76, 66, 0.36);
    border-radius: 10px;
}
QPushButton#DangerButton:hover {
    background-color: #DC4C42;
    color: #FFFFFF;
}

/* Modern Stepper */
QFrame#ModernStepper {
    background-color: #FFFFFF;
    border: 1px solid #D5D9EC;
    border-radius: 9px;
}
QFrame#ModernStepper:hover {
    border-color: #4645EB;
}
QLabel#StepperText {
    color: #1A1D33;
    font-size: 12px;
    font-weight: 700;
    padding: 0 8px;
}
QPushButton#StepperBtn {
    background-color: #F2F3FB;
    border: none;
    border-radius: 6px;
    padding: 0;
}
QPushButton#StepperBtn:hover {
    background-color: #E5E5FA;
}
QPushButton#StepperBtn:pressed {
    background-color: #D2D3F8;
}
QPushButton#StepperBtn:disabled {
    background-color: transparent;
}

QFrame#DetailHeaderCard, QFrame#HeroDeviceCard, QFrame#ControlSection, QFrame#SettingCard {
    background-color: #FFFFFF;
    border: 1px solid #E4E7F4;
    border-radius: 14px;
}
QFrame#HeroDeviceCard {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0.6, stop:0 #F6F7FE, stop:1 #FFFFFF);
}
QFrame#SubTabBar {
    border-bottom: 1px solid #E4E7F4;
}
QFrame#KpiCard {
    background-color: #F6F7FC;
    border: 1px solid #E4E7F4;
    border-radius: 11px;
}
QLabel[role="kpiLabel"] {
    color: #636988;
    font-size: 10.5px;
    font-weight: 500;
}
QLabel[role="kpiValue"] {
    color: #1A1D33;
    font-size: 14px;
    font-weight: 700;
}
QPushButton[subTab="true"] {
    background-color: transparent;
    color: #636988;
    border: none;
    border-bottom: 2.5px solid transparent;
    border-radius: 0px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton[subTab="true"]:hover {
    color: #1A1D33;
}
QPushButton[subTab="true"]:checked {
    color: #3633E2;
    border-bottom: 2.5px solid #4645EB;
}
QFrame#SettingCard:hover {
    border-color: #C7CCE3;
    background-color: #F9FAFE;
}
QFrame#ParamRow {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
}
QFrame#ParamRow[dirty="true"] {
    background-color: rgba(70, 69, 235, 0.06);
    border: 1px solid rgba(70, 69, 235, 0.36);
    border-radius: 10px;
}
QFrame#StickyActionFooter {
    background-color: #F4F5FD;
    border: 1px solid #D5D9EE;
    border-radius: 13px;
}
QFrame#StickyActionFooter[dirty="true"] {
    background-color: #EFEFFE;
    border: 1px solid #4645EB;
}
QFrame#EmptyCard {
    background-color: #FFFFFF;
    border: 1px dashed #CFD4EB;
    border-radius: 14px;
}
QFrame#ToastBanner {
    background-color: rgba(26, 29, 51, 242);
    color: #FFFFFF;
    border: 1px solid #6D6CFF;
    border-radius: 18px;
}
QSlider::groove:horizontal {
    border: none;
    height: 6px;
    background: #E2E5F3;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2D2AE6, stop:1 #6362F7);
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 2.5px solid #4645EB;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}
QSlider::handle:horizontal:hover {
    background: #4645EB;
    border-color: #2D2AE6;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 4px 0;
}
QScrollBar::handle:vertical {
    background: #CDD2E8;
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #A5ACC9;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
QTabWidget::pane {
    border: 1px solid #E4E7F4;
    border-radius: 12px;
    background-color: #F6F7FC;
    padding: 8px;
    margin-top: 6px;
}
QTabBar::tab {
    background-color: #FFFFFF;
    color: #4C5270;
    border: 1px solid #E2E5F3;
    padding: 7px 14px;
    margin-right: 6px;
    border-radius: 9px;
    font-weight: 600;
}
QTabBar::tab:hover {
    color: #3633E2;
    border-color: #4645EB;
}
QTabBar::tab:selected {
    background-color: #4645EB;
    color: #FFFFFF;
    border-color: #3633E2;
}
QComboBox {
    background-color: #FFFFFF;
    color: #1A1D33;
    border: 1px solid #D5D9EC;
    border-radius: 9px;
    padding: 6px 32px 6px 12px;
    font-size: 12px;
    font-weight: 600;
    min-height: 20px;
}
QComboBox:hover {
    border-color: #4645EB;
}
QComboBox::drop-down {
    border: none;
    width: 28px;
    background: transparent;
}
QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #1A1D33;
    border: 1px solid #D5D9EC;
    border-radius: 9px;
    padding: 4px;
    outline: 0;
    selection-background-color: #E5E5FA;
    selection-color: #2D2AE6;
}
QComboBox QAbstractItemView::item {
    min-height: 30px;
    padding: 4px 10px;
    border-radius: 7px;
    color: #1A1D33;
    background-color: transparent;
}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {
    background-color: #E5E5FA;
    color: #2D2AE6;
}
QTextEdit, QPlainTextEdit, QLineEdit {
    background-color: #FFFFFF;
    color: #1A1D33;
    border: 1px solid #D5D9EC;
    border-radius: 9px;
    padding: 6px 10px;
}
QLineEdit:focus {
    border-color: #4645EB;
}
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F6F7FC;
    border: 1px solid #E4E7F4;
    border-radius: 10px;
    gridline-color: #ECEEF7;
}
QHeaderView::section {
    background-color: #F1F2FA;
    color: #3D4260;
    border: none;
    padding: 7px 10px;
    font-weight: 600;
}
QMenu {
    background-color: #FFFFFF;
    color: #1A1D33;
    border: 1px solid #D5D9EC;
    border-radius: 10px;
    padding: 5px;
}
QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #4645EB;
    color: #FFFFFF;
}
QToolTip {
    background-color: #FFFFFF;
    color: #1A1D33;
    border: 1px solid #D5D9EC;
    border-radius: 7px;
    padding: 4px 8px;
}
"""


def get_stylesheet(theme: str = "light") -> str:
    return DARK_QSS if theme == "dark" else LIGHT_QSS
