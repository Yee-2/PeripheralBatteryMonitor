"""Modern Glass Slate Dark & Light Fluent QSS themes with interactive controls."""

from __future__ import annotations

DARK_QSS = """
QWidget {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    color: #F1F5F9;
    background-color: #0B1120;
}
QMainWindow, QDialog {
    background-color: #0B1120;
}
QLabel {
    background-color: transparent;
}
QFrame#TopBar {
    background-color: #111827;
    border-bottom: 1px solid #1F2937;
}
QLabel#AppTitle {
    font-size: 18px;
    font-weight: 700;
    color: #F8FAFC;
}
QLabel#SubtitleLabel {
    font-size: 12px;
    color: #94A3B8;
}
QFrame#SummaryPill {
    background-color: #1E293B;
    border: 1px solid #334155;
    border-radius: 10px;
}
QPushButton {
    background-color: #1E293B;
    color: #E2E8F0;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #283548;
    border-color: #475569;
}
QPushButton:pressed {
    background-color: #0F172A;
}
QPushButton#PrimaryButton {
    background-color: #0284C7;
    color: #FFFFFF;
    border: 1px solid #0EA5E9;
}
QPushButton#PrimaryButton:hover {
    background-color: #0EA5E9;
}
QPushButton[filterTab="true"] {
    background-color: #151F32;
    color: #94A3B8;
    border: 1px solid #1E293B;
    border-radius: 14px;
    padding: 5px 12px;
    font-size: 12px;
}
QPushButton[filterTab="true"]:hover {
    color: #E2E8F0;
    border-color: #334155;
}
QPushButton[filterTab="true"]:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #38BDF8;
}
QPushButton[segmented="true"] {
    background-color: #0F172A;
    color: #94A3B8;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
}
QPushButton[segmented="true"]:hover {
    color: #F8FAFC;
    border-color: #475569;
}
QPushButton[segmented="true"]:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #38BDF8;
}
QPushButton[presetChip="true"] {
    background-color: #0F172A;
    color: #94A3B8;
    border: 1px solid #283548;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 11px;
}
QPushButton[presetChip="true"]:hover {
    border-color: #38BDF8;
    color: #F8FAFC;
}
QPushButton#PinButton {
    background-color: transparent;
    border: 1px solid #334155;
    border-radius: 7px;
    padding: 3px 8px;
    font-size: 11px;
    color: #94A3B8;
}
QPushButton#PinButton:hover {
    border-color: #38BDF8;
    color: #F8FAFC;
}
QPushButton#PinButton:checked {
    background-color: rgba(14, 165, 233, 0.22);
    border-color: #38BDF8;
    color: #38BDF8;
}
QFrame#DeviceCard {
    background-color: #162033;
    border: 1px solid #253349;
    border-radius: 14px;
}
QFrame#DeviceCard:hover {
    border-color: #38BDF8;
    background-color: #1B2840;
}
QFrame#DeviceCard[selected="true"] {
    background-color: #1E2D47;
    border: 1.5px solid #38BDF8;
}
QFrame#DetailHeaderCard, QFrame#ControlSection {
    background-color: #162033;
    border: 1px solid #253349;
    border-radius: 14px;
}
QFrame#EmptyCard {
    background-color: #131C2E;
    border: 1px dashed #334155;
    border-radius: 14px;
}
QFrame#ToastBanner {
    background-color: rgba(15, 23, 42, 235);
    border: 1px solid #38BDF8;
    border-radius: 18px;
}
QSlider::groove:horizontal {
    border: none;
    height: 6px;
    background: #0F172A;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #0EA5E9;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #F8FAFC;
    border: 2px solid #38BDF8;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}
QSlider::handle:horizontal:hover {
    background: #38BDF8;
    border-color: #FFFFFF;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollArea > QWidget > QWidget {
    background-color: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 4px 0;
}
QScrollBar::handle:vertical {
    background: #334155;
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #475569;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QTabWidget::pane {
    border: 1px solid #334155;
    border-radius: 10px;
    background-color: #151F32;
    padding: 8px;
}
QTabBar::tab {
    background-color: #1E293B;
    color: #94A3B8;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #0284C7;
    color: #FFFFFF;
}
QSpinBox, QComboBox, QTextEdit, QPlainTextEdit, QLineEdit {
    background-color: #0F172A;
    color: #F1F5F9;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 5px 8px;
}
QTableWidget {
    background-color: #0F172A;
    alternate-background-color: #162033;
    border: 1px solid #334155;
    border-radius: 8px;
    gridline-color: #1E293B;
}
QHeaderView::section {
    background-color: #1E293B;
    color: #CBD5E1;
    border: none;
    padding: 6px;
    font-weight: 600;
}
QCheckBox {
    spacing: 8px;
    background-color: transparent;
}
"""

LIGHT_QSS = """
QWidget {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    color: #0F172A;
    background-color: #F1F5F9;
}
QMainWindow, QDialog {
    background-color: #F1F5F9;
}
QLabel {
    background-color: transparent;
}
QFrame#TopBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
}
QLabel#AppTitle {
    font-size: 18px;
    font-weight: 700;
    color: #0F172A;
}
QLabel#SubtitleLabel {
    font-size: 12px;
    color: #64748B;
}
QFrame#SummaryPill {
    background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}
QPushButton {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #F8FAFC;
    border-color: #94A3B8;
}
QPushButton#PrimaryButton {
    background-color: #0284C7;
    color: #FFFFFF;
    border: 1px solid #0284C7;
}
QPushButton#PrimaryButton:hover {
    background-color: #0369A1;
}
QPushButton[filterTab="true"] {
    background-color: #E2E8F0;
    color: #475569;
    border: 1px solid #CBD5E1;
    border-radius: 14px;
    padding: 5px 12px;
    font-size: 12px;
}
QPushButton[filterTab="true"]:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #0284C7;
}
QPushButton[segmented="true"] {
    background-color: #F8FAFC;
    color: #475569;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
}
QPushButton[segmented="true"]:checked {
    background-color: #0284C7;
    color: #FFFFFF;
    border-color: #0284C7;
}
QPushButton[presetChip="true"] {
    background-color: #F1F5F9;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 11px;
}
QPushButton[presetChip="true"]:hover {
    border-color: #0284C7;
    color: #0284C7;
}
QPushButton#PinButton {
    background-color: transparent;
    border: 1px solid #CBD5E1;
    border-radius: 7px;
    padding: 3px 8px;
    font-size: 11px;
    color: #64748B;
}
QPushButton#PinButton:checked {
    background-color: rgba(2, 132, 199, 0.14);
    border-color: #0284C7;
    color: #0284C7;
}
QFrame#DeviceCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
}
QFrame#DeviceCard:hover {
    border-color: #0EA5E9;
}
QFrame#DeviceCard[selected="true"] {
    background-color: #F0F9FF;
    border: 1.5px solid #0284C7;
}
QFrame#DetailHeaderCard, QFrame#ControlSection {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
}
QFrame#EmptyCard {
    background-color: #FFFFFF;
    border: 1px dashed #CBD5E1;
    border-radius: 14px;
}
QFrame#ToastBanner {
    background-color: rgba(15, 23, 42, 235);
    color: #FFFFFF;
    border: 1px solid #0EA5E9;
    border-radius: 18px;
}
QSlider::groove:horizontal {
    border: none;
    height: 6px;
    background: #E2E8F0;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #0284C7;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 2px solid #0284C7;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollArea > QWidget > QWidget {
    background-color: transparent;
}
QTabWidget::pane {
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    background-color: #FFFFFF;
    padding: 8px;
}
QTabBar::tab {
    background-color: #E2E8F0;
    color: #475569;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #0284C7;
    color: #FFFFFF;
}
QSpinBox, QComboBox, QTextEdit, QPlainTextEdit, QLineEdit {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 8px;
}
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    gridline-color: #E2E8F0;
}
QHeaderView::section {
    background-color: #F1F5F9;
    color: #334155;
    border: none;
    padding: 6px;
    font-weight: 600;
}
"""


def get_stylesheet(theme: str = "dark") -> str:
    return LIGHT_QSS if theme == "light" else DARK_QSS
