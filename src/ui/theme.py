"""v3.2.0 Round 2 Indigo-Blue Minimal Fluent themes closely matching PBM-UI-v32 design draft."""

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
    "card_selected": "#DCDDF9",
    "elevated": "#F5F6FC",
    "input": "#FFFFFF",
    "border": "#E2E5F2",
    "border_strong": "#C7CCE3",
    "accent": "#4645EB",
    "accent_solid": "#2D2AE6",
    "text": "#11152D",
    "text_secondary": "#3D4260",
    "text_muted": "#676E8E",
    "text_dim": "#8A90B0",
    "success": "#17B26A",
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
    border-right: 1px solid #242947;
}
QWidget#MainPane, QFrame#MainPane {
    background-color: #191C32;
}
QFrame#TopBar {
    background-color: #141729;
    border-bottom: 1px solid #242947;
}
QFrame#Hairline {
    background-color: #2A2F50;
    border: none;
    max-height: 1px;
    min-height: 1px;
}
QFrame#PetDockRow {
    background-color: transparent;
    border-top: 1px solid #242947;
}
QLabel {
    background-color: transparent;
}
QLabel[role="muted"] {
    color: #969DC0;
    font-size: 12px;
}
QLabel[role="hint"] {
    color: #8E95B8;
    font-size: 11px;
}
QLabel[role="sectionTitle"] {
    color: #9FA1FF;
    font-size: 12.5px;
    font-weight: 700;
}
QLabel[role="sidebarTitle"] {
    color: #F1F3FF;
    font-size: 17px;
    font-weight: 800;
}
QLabel[role="paramLabel"] {
    color: #ECEEFF;
    font-size: 14px;
    font-weight: 700;
}
QLabel[role="valueLabel"] {
    color: #9FA1FF;
    font-size: 13.5px;
    font-weight: 700;
}
QLabel[role="valueLabel"][dirty="true"] {
    color: #FFDA68;
}
QLabel[role="dirtyBadge"] {
    background-color: rgba(109, 108, 255, 0.16);
    color: #B9BAFF;
    border: 1px solid rgba(109, 108, 255, 0.45);
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 700;
}
QLabel[role="readonlyHintBadge"] {
    background-color: rgba(150, 157, 192, 0.12);
    color: #969DC0;
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 600;
}
QLabel#AppTitle {
    font-size: 15.5px;
    font-weight: 800;
    color: #F4F5FF;
}
QLabel#SubtitleLabel {
    font-size: 12px;
    color: #969DC0;
}
QFrame#FilterTrack {
    background-color: #1A1E36;
    border: none;
    border-radius: 10px;
}

/* Connected Segmented Choice Bar (design draft style) */
QFrame#SegmentedBar, QFrame#SegmentedGroup {
    background-color: #141729;
    border: 1px solid #32385E;
    border-radius: 9px;
}

/* 5-tier button hierarchy */
QPushButton {
    background-color: #202440;
    color: #E8EAFA;
    border: 1px solid #333960;
    border-radius: 9px;
    padding: 6px 14px;
    font-size: 12.5px;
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
    background-color: #4645EB;
    color: #FFFFFF;
    border: 1px solid #5958F5;
    border-radius: 10px;
    min-height: 40px;
    padding: 0 22px;
    font-size: 13.5px;
    font-weight: 700;
}
QPushButton#PrimaryButton:hover {
    background-color: #5554F7;
}
QPushButton#PrimaryButton:pressed {
    background-color: #3634D1;
}
QPushButton#PrimaryButton:focus {
    border-color: #B4B5FF;
}
QPushButton#PrimaryButton:disabled {
    background-color: #202440;
    color: #6D7496;
    border-color: #2E345A;
}
QPushButton[btnRole="secondary"] {
    background-color: transparent;
    color: #E2E5F8;
    border: 1px solid #3B426E;
    border-radius: 10px;
    min-height: 40px;
    padding: 0 18px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton[btnRole="secondary"]:hover {
    background-color: #23284A;
    border-color: #6D6CFF;
    color: #FFFFFF;
}
QPushButton[btnRole="secondary"]:pressed {
    background-color: #181B32;
}
QPushButton[btnRole="secondary"]:focus {
    border-color: #8E90FF;
}
QPushButton[btnRole="secondary"]:disabled {
    background-color: transparent;
    color: #6D7496;
    border-color: #262B4A;
}
QPushButton[btnRole="ghost"] {
    background-color: transparent;
    color: #CBD0E8;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 0 10px;
}
QPushButton[btnRole="icon"] {
    background-color: transparent;
    color: #CBD0E8;
    border: 1px solid transparent;
    border-radius: 10px;
    min-width: 40px;
    min-height: 40px;
    padding: 0;
}
QPushButton[btnRole="ghost"]:hover, QPushButton[btnRole="icon"]:hover {
    background-color: rgba(109, 108, 255, 0.16);
    color: #FFFFFF;
}
QPushButton[btnRole="ghost"]:pressed, QPushButton[btnRole="icon"]:pressed {
    background-color: rgba(109, 108, 255, 0.24);
}
QPushButton[btnRole="ghost"]:focus, QPushButton[btnRole="icon"]:focus {
    border-color: #8E90FF;
}
QPushButton[btnRole="icon"]:disabled {
    color: #6D7496;
}
QPushButton[filterTab="true"] {
    background-color: transparent;
    color: #969DC0;
    border: none;
    border-radius: 7px;
    padding: 4px 6px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton[filterTab="true"]:hover {
    color: #F1F3FF;
    background-color: rgba(109, 108, 255, 0.14);
}
QPushButton[filterTab="true"]:checked {
    background-color: #4645EB;
    color: #FFFFFF;
}
QPushButton[segmented="true"] {
    background-color: transparent;
    color: #B4BAE0;
    border: none;
    border-right: 1px solid #2C3256;
    border-radius: 0px;
    padding: 9px 14px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton[segmented="true"][segPos="first"] {
    border-top-left-radius: 8px;
    border-bottom-left-radius: 8px;
}
QPushButton[segmented="true"][segPos="last"] {
    border-right: none;
    border-top-right-radius: 8px;
    border-bottom-right-radius: 8px;
}
QPushButton[segmented="true"][segPos="only"] {
    border-right: none;
    border-radius: 8px;
}
QPushButton[segmented="true"]:hover {
    color: #FFFFFF;
    background-color: rgba(109, 108, 255, 0.14);
}
QPushButton[segmented="true"]:checked {
    background-color: #4645EB;
    color: #FFFFFF;
    border-right-color: #4645EB;
}
QPushButton[presetChip="true"] {
    background-color: transparent;
    color: #969DC0;
    border: 1px solid #2D3356;
    border-radius: 7px;
    padding: 3px 10px;
    font-size: 11.5px;
}
QPushButton[presetChip="true"]:hover {
    border-color: #6D6CFF;
    color: #F4F5FF;
}
QPushButton[presetChip="true"][activePreset="true"] {
    background-color: rgba(109, 108, 255, 0.22);
    border-color: #6D6CFF;
    color: #C2C3FF;
}

/* Modern Stepper */
QFrame#ModernStepper {
    background-color: #141729;
    border: 1px solid #383E66;
    border-radius: 9px;
    min-height: 38px;
}
QFrame#ModernStepper:hover {
    border-color: #6D6CFF;
}
QLabel#StepperText {
    color: #F1F3FF;
    font-size: 13.5px;
    font-weight: 700;
    padding: 0 12px;
}
QPushButton#StepperBtn {
    background-color: transparent;
    border: none;
    border-radius: 7px;
    padding: 0;
}
QPushButton#StepperBtn:hover {
    background-color: #252A4A;
}
QPushButton#StepperBtn:pressed {
    background-color: #4645EB;
}
QPushButton#StepperBtn:disabled {
    background-color: transparent;
}

QFrame#ControlSection, QFrame#SettingCard {
    background-color: #1D213B;
    border: 1px solid #2A2F50;
    border-radius: 14px;
}
QFrame#SettingCard:hover {
    border-color: #3F4674;
    background-color: #222645;
}
QFrame#SubTabBar {
    border-bottom: 1px solid #2C3256;
}
QFrame#KpiCard {
    background-color: #141729;
    border: 1px solid #2A2F50;
    border-radius: 11px;
}
QLabel[role="kpiLabel"] {
    color: #969DC0;
    font-size: 11px;
    font-weight: 500;
}
QLabel[role="kpiValue"] {
    color: #F1F3FF;
    font-size: 14.5px;
    font-weight: 700;
}
QPushButton[subTab="true"] {
    background-color: transparent;
    color: #969DC0;
    border: none;
    border-bottom: 3px solid transparent;
    border-radius: 0px;
    padding: 8px 4px 10px 4px;
    margin-right: 28px;
    font-size: 14.5px;
    font-weight: 600;
}
QPushButton[subTab="true"]:hover {
    color: #E8EAFA;
}
QPushButton[subTab="true"]:checked {
    color: #9C9EFF;
    font-weight: 700;
    border-bottom: 3px solid #6D6CFF;
}
QFrame#ParamGroupCard {
    background-color: #1D213B;
    border: 1px solid #2C3256;
    border-radius: 13px;
}
QFrame#ParamRow {
    background-color: transparent;
    border: none;
    border-bottom: 1px solid #2A3052;
    border-radius: 0px;
}
QFrame#ParamRow[lastRow="true"] {
    border-bottom: none;
}
QFrame#ParamRow[dirty="true"] {
    background-color: rgba(109, 108, 255, 0.09);
    border-bottom: 1px solid #6D6CFF;
}
QFrame#ParamRow[lastRow="true"][dirty="true"] {
    border-bottom: none;
    border-bottom-left-radius: 12px;
    border-bottom-right-radius: 12px;
}
QFrame#StickyActionFooter {
    background-color: #191C32;
    border: none;
    border-top: 1px solid #2E345A;
    border-radius: 0px;
}
QFrame#StickyActionFooter[dirty="true"] {
    background-color: #191C32;
    border-top: 1px solid #3B4270;
}
QFrame#EmptyCard {
    background-color: transparent;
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
    height: 7px;
    background: #2B3052;
    border-radius: 3.5px;
}
QSlider::sub-page:horizontal {
    background: #5554F7;
    border-radius: 3.5px;
}
QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 3px solid #5554F7;
    width: 16px;
    height: 16px;
    margin: -7px 0;
    border-radius: 11px;
}
QSlider::handle:horizontal:hover {
    background: #EEF0FF;
    border-color: #8E90FF;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 6px;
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
    font-size: 12.5px;
    font-weight: 600;
    min-height: 22px;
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
    padding: 7px 14px;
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
    color: #11152D;
    background-color: transparent;
}
QMainWindow, QDialog, QMessageBox {
    background-color: #EEF0FA;
}
QWidget#SidebarPane, QFrame#SidebarPane {
    background-color: #EEF0FA;
    border-right: 1px solid #DFE2F2;
}
QWidget#MainPane, QFrame#MainPane {
    background-color: #FFFFFF;
}
QFrame#TopBar {
    background-color: #F3F4FC;
    border-bottom: 1px solid #E2E5F2;
}
QFrame#Hairline {
    background-color: #E5E8F5;
    border: none;
    max-height: 1px;
    min-height: 1px;
}
QFrame#PetDockRow {
    background-color: transparent;
    border-top: 1px solid #DFE2F2;
}
QLabel {
    background-color: transparent;
}
QLabel[role="muted"] {
    color: #676E8E;
    font-size: 12px;
}
QLabel[role="hint"] {
    color: #676E8E;
    font-size: 11px;
}
QLabel[role="sectionTitle"] {
    color: #2D2AE6;
    font-size: 12.5px;
    font-weight: 700;
}
QLabel[role="sidebarTitle"] {
    color: #11152D;
    font-size: 17px;
    font-weight: 800;
}
QLabel[role="paramLabel"] {
    color: #11152D;
    font-size: 14px;
    font-weight: 700;
}
QLabel[role="valueLabel"] {
    color: #2D2AE6;
    font-size: 13.5px;
    font-weight: 700;
}
QLabel[role="valueLabel"][dirty="true"] {
    color: #B45309;
}
QLabel[role="dirtyBadge"] {
    background-color: rgba(45, 42, 230, 0.10);
    color: #2D2AE6;
    border: 1px solid rgba(45, 42, 230, 0.35);
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 700;
}
QLabel[role="readonlyHintBadge"] {
    background-color: #F2F3FB;
    color: #676E8E;
    border-radius: 6px;
    padding: 1px 7px;
    font-size: 10px;
    font-weight: 600;
}
QLabel#AppTitle {
    font-size: 15.5px;
    font-weight: 800;
    color: #11152D;
}
QLabel#SubtitleLabel {
    font-size: 12px;
    color: #676E8E;
}
QFrame#FilterTrack {
    background-color: #E3E5F4;
    border: none;
    border-radius: 10px;
}

/* Connected Segmented Choice Bar matching PBM-UI-v32 */
QFrame#SegmentedBar, QFrame#SegmentedGroup {
    background-color: #FFFFFF;
    border: 1px solid #C8CDE3;
    border-radius: 9px;
}

/* 5-tier button hierarchy */
QPushButton {
    background-color: #FFFFFF;
    color: #2A2E48;
    border: 1px solid #D5D9EC;
    border-radius: 9px;
    padding: 6px 14px;
    font-size: 12.5px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #F4F5FD;
    border-color: #4645EB;
    color: #2D2AE6;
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
    background-color: #2D2AE6;
    color: #FFFFFF;
    border: 1px solid #2D2AE6;
    border-radius: 10px;
    min-height: 40px;
    padding: 0 22px;
    font-size: 13.5px;
    font-weight: 700;
}
QPushButton#PrimaryButton:hover {
    background-color: #3B38F5;
}
QPushButton#PrimaryButton:pressed {
    background-color: #221FC4;
}
QPushButton#PrimaryButton:focus {
    border-color: #9FA1FF;
}
QPushButton#PrimaryButton:disabled {
    background-color: #E4E6F4;
    color: #9AA0BA;
    border-color: #D5D9EC;
}
QPushButton[btnRole="secondary"] {
    background-color: #FFFFFF;
    color: #1F233D;
    border: 1px solid #C8CDE3;
    border-radius: 10px;
    min-height: 40px;
    padding: 0 18px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton[btnRole="secondary"]:hover {
    background-color: #F3F4FD;
    border-color: #4645EB;
    color: #2D2AE6;
}
QPushButton[btnRole="secondary"]:pressed {
    background-color: #E5E5FA;
}
QPushButton[btnRole="secondary"]:focus {
    border-color: #4645EB;
}
QPushButton[btnRole="secondary"]:disabled {
    background-color: #F3F4FA;
    color: #9AA0BA;
    border-color: #E2E5F1;
}
QPushButton[btnRole="ghost"] {
    background-color: transparent;
    color: #3D4260;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 0 10px;
}
QPushButton[btnRole="icon"] {
    background-color: transparent;
    color: #2A2E48;
    border: 1px solid transparent;
    border-radius: 10px;
    min-width: 40px;
    min-height: 40px;
    padding: 0;
}
QPushButton[btnRole="ghost"]:hover, QPushButton[btnRole="icon"]:hover {
    background-color: #E5E5FA;
    color: #2D2AE6;
}
QPushButton[btnRole="ghost"]:pressed, QPushButton[btnRole="icon"]:pressed {
    background-color: #D5D6F7;
}
QPushButton[btnRole="ghost"]:focus, QPushButton[btnRole="icon"]:focus {
    border-color: #4645EB;
}
QPushButton[btnRole="icon"]:disabled {
    color: #9AA0BA;
}
QPushButton[filterTab="true"] {
    background-color: transparent;
    color: #636988;
    border: none;
    border-radius: 7px;
    padding: 4px 6px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton[filterTab="true"]:hover {
    color: #11152D;
    background-color: rgba(255, 255, 255, 0.72);
}
QPushButton[filterTab="true"]:checked {
    background-color: #FFFFFF;
    color: #2D2AE6;
}
QPushButton[segmented="true"] {
    background-color: transparent;
    color: #1A1D33;
    border: none;
    border-right: 1px solid #D5D9EC;
    border-radius: 0px;
    padding: 9px 14px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton[segmented="true"][segPos="first"] {
    border-top-left-radius: 8px;
    border-bottom-left-radius: 8px;
}
QPushButton[segmented="true"][segPos="last"] {
    border-right: none;
    border-top-right-radius: 8px;
    border-bottom-right-radius: 8px;
}
QPushButton[segmented="true"][segPos="only"] {
    border-right: none;
    border-radius: 8px;
}
QPushButton[segmented="true"]:hover {
    background-color: #F2F3FC;
    color: #2D2AE6;
}
QPushButton[segmented="true"]:checked {
    background-color: #2D2AE6;
    color: #FFFFFF;
    border-right-color: #2D2AE6;
}
QPushButton[presetChip="true"] {
    background-color: transparent;
    color: #4C5270;
    border: 1px solid #D5D9EC;
    border-radius: 7px;
    padding: 3px 10px;
    font-size: 11.5px;
}
QPushButton[presetChip="true"]:hover {
    border-color: #4645EB;
    color: #2D2AE6;
    background-color: #F2F3FC;
}
QPushButton[presetChip="true"][activePreset="true"] {
    background-color: #E5E5FA;
    border-color: #4645EB;
    color: #2D2AE6;
}

/* Modern Stepper */
QFrame#ModernStepper {
    background-color: #FFFFFF;
    border: 1px solid #C8CDE3;
    border-radius: 9px;
    min-height: 38px;
}
QFrame#ModernStepper:hover {
    border-color: #4645EB;
}
QLabel#StepperText {
    color: #11152D;
    font-size: 13.5px;
    font-weight: 700;
    padding: 0 12px;
}
QPushButton#StepperBtn {
    background-color: transparent;
    border: none;
    border-radius: 7px;
    padding: 0;
}
QPushButton#StepperBtn:hover {
    background-color: #ECECFE;
}
QPushButton#StepperBtn:pressed {
    background-color: #D6D7F8;
}
QPushButton#StepperBtn:disabled {
    background-color: transparent;
}

QFrame#ControlSection, QFrame#SettingCard {
    background-color: #FFFFFF;
    border: 1px solid #E4E7F4;
    border-radius: 14px;
}
QFrame#SettingCard:hover {
    border-color: #C7CCE3;
    background-color: #F9FAFE;
}
QFrame#SubTabBar {
    border-bottom: 1px solid #DFE2F2;
}
QFrame#KpiCard {
    background-color: #F6F7FC;
    border: 1px solid #E4E7F4;
    border-radius: 11px;
}
QLabel[role="kpiLabel"] {
    color: #636988;
    font-size: 11px;
    font-weight: 500;
}
QLabel[role="kpiValue"] {
    color: #11152D;
    font-size: 14.5px;
    font-weight: 700;
}
QPushButton[subTab="true"] {
    background-color: transparent;
    color: #3D4260;
    border: none;
    border-bottom: 3px solid transparent;
    border-radius: 0px;
    padding: 8px 4px 10px 4px;
    margin-right: 28px;
    font-size: 14.5px;
    font-weight: 600;
}
QPushButton[subTab="true"]:hover {
    color: #11152D;
}
QPushButton[subTab="true"]:checked {
    color: #2D2AE6;
    font-weight: 700;
    border-bottom: 3px solid #2D2AE6;
}
QFrame#ParamGroupCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E5F2;
    border-radius: 13px;
}
QFrame#ParamRow {
    background-color: transparent;
    border: none;
    border-bottom: 1px solid #E8EBF6;
    border-radius: 0px;
}
QFrame#ParamRow[lastRow="true"] {
    border-bottom: none;
}
QFrame#ParamRow[dirty="true"] {
    background-color: rgba(45, 42, 230, 0.045);
    border-bottom: 1px solid #4645EB;
}
QFrame#ParamRow[lastRow="true"][dirty="true"] {
    border-bottom: none;
    border-bottom-left-radius: 12px;
    border-bottom-right-radius: 12px;
}
QFrame#StickyActionFooter {
    background-color: #FFFFFF;
    border: none;
    border-top: 1px solid #DFE2F2;
    border-radius: 0px;
}
QFrame#StickyActionFooter[dirty="true"] {
    background-color: #FFFFFF;
    border-top: 1px solid #D5D9EC;
}
QFrame#EmptyCard {
    background-color: transparent;
    border: 1px dashed #CFD4EB;
    border-radius: 14px;
}
QFrame#ToastBanner {
    background-color: rgba(17, 21, 45, 244);
    color: #FFFFFF;
    border: 1px solid #6D6CFF;
    border-radius: 18px;
}
QSlider::groove:horizontal {
    border: none;
    height: 7px;
    background: #DFE2F2;
    border-radius: 3.5px;
}
QSlider::sub-page:horizontal {
    background: #2D2AE6;
    border-radius: 3.5px;
}
QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 3px solid #2D2AE6;
    width: 16px;
    height: 16px;
    margin: -7px 0;
    border-radius: 11px;
}
QSlider::handle:horizontal:hover {
    background: #EFEFFE;
    border-color: #4645EB;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 6px;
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
    color: #2D2AE6;
    border-color: #4645EB;
}
QTabBar::tab:selected {
    background-color: #2D2AE6;
    color: #FFFFFF;
    border-color: #2D2AE6;
}
QComboBox {
    background-color: #FFFFFF;
    color: #11152D;
    border: 1px solid #D5D9EC;
    border-radius: 9px;
    padding: 6px 32px 6px 12px;
    font-size: 12.5px;
    font-weight: 600;
    min-height: 22px;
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
    color: #11152D;
    border: 1px solid #D5D9EC;
    border-radius: 9px;
    padding: 4px;
    outline: 0;
    selection-background-color: #DCDDF9;
    selection-color: #2D2AE6;
}
QComboBox QAbstractItemView::item {
    min-height: 30px;
    padding: 4px 10px;
    border-radius: 7px;
}
QTextEdit, QPlainTextEdit, QLineEdit {
    background-color: #FFFFFF;
    color: #11152D;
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
    color: #11152D;
    border: 1px solid #D5D9EC;
    border-radius: 10px;
    padding: 5px;
}
QMenu::item {
    padding: 7px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #2D2AE6;
    color: #FFFFFF;
}
QToolTip {
    background-color: #FFFFFF;
    color: #11152D;
    border: 1px solid #D5D9EC;
    border-radius: 7px;
    padding: 4px 8px;
}
"""


def get_stylesheet(theme: str = "light") -> str:
    return DARK_QSS if theme == "dark" else LIGHT_QSS
