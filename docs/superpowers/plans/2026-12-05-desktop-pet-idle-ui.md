# Desktop Pet, Idle Resource, and UI Polish Implementation Plan

> **For agentic workers:** Implement natively in this session, task by task, with focused regression checks and a final diff review. Do not dispatch subagents.

**Goal:** Make disabling the desktop pet hide every desktop overlay, fix the pet timer lifecycle, refine the app’s button/icon styling, and reduce avoidable idle work while retaining 15-second monitoring.

**Architecture:** Keep `floating_pet_enabled` as the sole visibility switch for the top-level pet and popup. Remove the sidebar-only mode and make timer cadence follow visibility and interaction state. Preserve the existing Qt, dark/light palettes, Lucide icon system, backend scan behavior, and bounded caches.

**Tech Stack:** Python 3.12, PyQt6, Qt Style Sheets, pytest, Git.

**Spec:** `docs/superpowers/specs/2026-12-05-desktop-pet-ui-and-idle-resource-design.md`

## Global Constraints

- Unchecking the pet setting hides the pet, device popup, and every floating battery bar.
- Disabling the pet leaves monitoring, tray updates, notifications, and the main window running.
- Ignore legacy `floating_sidebar_enabled` config data without breaking config loading.
- Keep `poll_interval_sec` at the user-selected default of 15 seconds.
- Retain dark/light themes and existing device-control behavior.
- Target memory remains about 50 MB; measure before claiming success. The installed v3.0.2 process measured 74.9 MiB private bytes and 116.9 MiB working set in a final read-only check.
- Do not run live hardware tests during routine validation.

## Review Focus

- Legacy config contains `floating_sidebar_enabled: true`: the loader ignores the obsolete field and pet remains disabled. Test in Task 1.
- A wireless device update arrives while the pet is disabled: no overlay or popup is shown. Test in Task 1.
- Pet is shown with auto-peek off or fixed docking: the animation timer remains active. Test in Task 2.
- Pet is disabled while a popup and charging animation are active: popup and pet timers stop; re-enabling restores current device data. Test in Tasks 1–2.
- A settings refresh while the pet is disabled keeps popup rows and the empty-state placeholder cleared. Test in Task 1.
- Auto-peek expires while the device popup is open: closing the popup starts a fresh auto-peek timer. Test in Task 2.
- Dark and light themes keep clear focus, hover, pressed, and disabled button states with readable icon contrast. Check in Task 3 and the offline UI test run in Task 4.

---

## File Map

- `src/config.py`: remove the obsolete sidebar setting; `load_config()` already filters unknown JSON keys.
- `src/ui/floating_pet.py`: make disable hide the entire overlay, remove sidebar rendering, and align timer lifecycle/rate with visibility and interaction.
- `src/ui/settings_dialog.py`: remove the sidebar toggle and explain that disabling the pet hides all desktop overlays.
- `src/ui/main_window.py`, `src/ui/tray.py`, `app.py`: synchronize labels, icons, checked state, and enable/disable notifications.
- `src/ui/theme.py`: apply consistent button hierarchy and interaction states in both palettes.
- `src/ui/control_panel.py`, `src/ui/device_card.py`: align action-button role/icon sizing where existing controls need it.
- `tests/test_v3_features.py`: add regression coverage for legacy config, hidden overlays, and timer lifecycle.
- `docs/superpowers/specs/...`: approved design; do not change scope without discussing it.

### Task 1: Make Pet Disable Hide All Desktop Overlays

**Files:**
- Modify: `src/config.py`
- Modify: `src/ui/floating_pet.py`
- Modify: `src/ui/settings_dialog.py`
- Modify: `src/ui/main_window.py`
- Modify: `src/ui/tray.py`
- Modify: `app.py`
- Test: `tests/test_v3_features.py`

**Interfaces:**
- Consumes: `AppConfig.floating_pet_enabled`, `FloatingPetWidget.set_enabled(bool)`, and `FloatingPetWidget.update_devices(list[DeviceInfo])`.
- Produces: the pet-enabled flag is the sole switch for all desktop overlays; legacy sidebar JSON is ignored.

- [x] **Step 1: Add failing regression tests**

Add `test_disabled_pet_stays_hidden_after_device_updates` to construct a disabled pet, pass it a wireless `DeviceInfo`, and assert the pet and popup remain hidden and their timers remain inactive. Add `test_disabled_pet_config_refresh_keeps_popup_rows_cleared` to confirm a theme/config refresh does not recreate popup rows or its empty-state placeholder while disabled. Add `test_legacy_sidebar_setting_is_ignored` to load a JSON config containing `floating_pet_enabled: false` and `floating_sidebar_enabled: true`; verify it loads with pet disabled and `getattr(config, "floating_sidebar_enabled", False)` is false.

- [x] **Step 2: Run the two regression tests and confirm they fail for the current behavior**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_v3_features.py::test_disabled_pet_stays_hidden_after_device_updates tests/test_v3_features.py::test_disabled_pet_config_refresh_keeps_popup_rows_cleared tests/test_v3_features.py::test_legacy_sidebar_setting_is_ignored -q`

Expected: the overlay test fails because the sidebar is shown; the legacy-config assertion fails until the obsolete field is removed/ignored.

- [x] **Step 3: Remove sidebar mode and make disable hide/clear overlays**

Remove `floating_sidebar_enabled` from `AppConfig` and its sanitizer, delete its SettingsDialog control and FloatingPet sidebar geometry/paint/input branches, and keep legacy JSON compatibility through the existing valid-field filter. In `set_enabled(False)`, stop pet timers, hide and clear the popup, reset transient hover/drag state, then hide the full pet widget. When disabled, `update_devices()` stores the latest device list but does not show or repaint an overlay. Change user-facing labels and tray/action text to explicit “开启/关闭桌宠” language.

- [x] **Step 4: Re-run the two regression tests and confirm they pass**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_v3_features.py::test_disabled_pet_stays_hidden_after_device_updates tests/test_v3_features.py::test_disabled_pet_config_refresh_keeps_popup_rows_cleared tests/test_v3_features.py::test_legacy_sidebar_setting_is_ignored -q`

Expected: PASS; no floating widget or popup becomes visible while disabled.

- [x] **Step 5: Commit Task 1**

Commit only the Task 1 source and test files with message `fix: fully hide desktop overlays when pet is disabled`.

### Task 2: Fix Pet Animation and Reduce Idle Repaints

**Files:**
- Modify: `src/ui/floating_pet.py`
- Test: `tests/test_v3_features.py`

**Interfaces:**
- Consumes: Task 1’s single enabled state and the existing `_anim_timer`, `_peek_timer`, hover timers, and popup lifecycle.
- Produces: visible pet animation remains active independently of auto-peek; hidden pet has no active pet timers.

- [x] **Step 1: Add failing timer lifecycle tests**

Add `test_pet_animation_remains_active_when_auto_peek_is_disabled` that shows an enabled pet with auto-peek off, processes Qt events, and asserts `_anim_timer.isActive()` with a 66 ms idle interval. Add `test_auto_peek_timer_starts_when_enabled_at_runtime` for enabling auto-peek while the pet is already visible, `test_auto_peek_restarts_after_popup_closes_after_timeout` for restarting the one-shot timer after its first expiry was deferred by an open popup, and `test_switching_to_fixed_mode_exits_peek` for restoring the pet when leaving edge-dock mode while half-hidden. Add `test_hidden_pet_stops_animation_and_related_timers` that disables a visible pet and asserts `_anim_timer`, `_hover_open_timer`, `_hover_close_timer`, `_peek_timer`, and charging-row shimmer are stopped and the popup is hidden.

- [x] **Step 2: Run the timer regression tests and confirm the auto-peek case fails**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_v3_features.py::test_pet_animation_remains_active_when_auto_peek_is_disabled tests/test_v3_features.py::test_auto_peek_timer_starts_when_enabled_at_runtime tests/test_v3_features.py::test_auto_peek_restarts_after_popup_closes_after_timeout tests/test_v3_features.py::test_switching_to_fixed_mode_exits_peek tests/test_v3_features.py::test_hidden_pet_stops_animation_and_related_timers -q`

Expected: the animation test fails because `showEvent()` stops `_anim_timer`; runtime auto-peek and fixed-mode tests fail because `update_config()` does not reconcile the peek timer or exit an active peek after those changes.

- [x] **Step 3: Separate animation and auto-peek lifecycles**

In `showEvent()`, start/stop animation solely from pet visibility/enabled state; independently start `_peek_timer` only when auto-peek is enabled in edge-dock mode. In `update_config()`, start or stop `_peek_timer` when auto-peek/mode/enabled state changes, and call `_exit_peek()` when disabling auto-peek or switching away from edge-dock while half-hidden. Use a 66 ms idle animation cadence and 33 ms while hovered; return to 66 ms on leave. Ensure `set_enabled(False)` and `hideEvent()` stop all related timers.

- [x] **Step 4: Re-run timer regression tests and confirm they pass**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_v3_features.py::test_pet_animation_remains_active_when_auto_peek_is_disabled tests/test_v3_features.py::test_auto_peek_timer_starts_when_enabled_at_runtime tests/test_v3_features.py::test_auto_peek_restarts_after_popup_closes_after_timeout tests/test_v3_features.py::test_switching_to_fixed_mode_exits_peek tests/test_v3_features.py::test_hidden_pet_stops_animation_and_related_timers -q`

Expected: PASS; visible animation and runtime mode changes are reflected immediately, and disabling leaves no pet timers active.

- [x] **Step 5: Commit Task 2**

Commit only Task 2 source and test files with message `perf: reduce idle pet animation work`.

### Task 3: Unify Button and Icon Styling

**Files:**
- Modify: `src/ui/theme.py`
- Modify: `src/ui/settings_dialog.py`
- Modify: `src/ui/main_window.py`
- Modify: `src/ui/control_panel.py`
- Modify: `src/ui/device_card.py`
- Modify: `src/ui/tray.py`
- Modify: `app.py`
- Test: `tests/test_v3_features.py`

**Interfaces:**
- Consumes: existing `get_stylesheet(theme)`, `btnRole`/object-name selectors, and Lucide SVG icon helpers.
- Produces: a consistent primary/secondary/icon button hierarchy and synchronized pet labels in both themes.

- [x] **Step 1: Add a focused stylesheet regression check**

Add `test_action_button_states_exist_in_both_themes` to assert `get_stylesheet("dark")` and `get_stylesheet("light")` each provide focus, hover, pressed, and disabled states for the button roles used in settings and device controls. Add `test_toolbar_and_settings_action_icons_are_16px` to verify the main pet/refresh actions, device control action, settings tabs, and settings primary action use the shared 16 px icon size.

- [x] **Step 2: Run the style regression check and confirm the missing state fails**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_v3_features.py::test_action_button_states_exist_in_both_themes tests/test_v3_features.py::test_toolbar_and_settings_action_icons_are_16px -q`

Expected: the state test fails for the missing focus states; the size test fails for current 13–15 px inconsistency.

- [x] **Step 3: Refine existing Qt styles and action control roles**

In both palette sections of `theme.py`, align button height, padding, radius, icon-button hit area, focus indication, and readable disabled/hover/pressed colors. Keep `PrimaryButton`, `btnRole="secondary"`, and `btnRole="icon"` as the hierarchy. In the UI modules, ensure toolbar, settings, device actions, and theme refreshes set icon sizes/colors consistently; use explicit “开启/关闭桌宠” labels where the action is shown.

- [x] **Step 4: Re-run the style regression check and confirm it passes**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_v3_features.py::test_action_button_states_exist_in_both_themes tests/test_v3_features.py::test_toolbar_and_settings_action_icons_are_16px -q`

Expected: PASS for dark/light interaction states and shared 16 px action icons.

- [x] **Step 5: Commit Task 3**

Commit only Task 3 source and test files with message `style: unify action buttons and icon states`.

### Task 4: Review Config Propagation, Resource Lifetimes, and Offline Tests

**Files:**
- Review: `app.py`, `src/ui/main_window.py`, `src/ui/tray.py`, `src/ui/floating_pet.py`, `src/core/monitor.py`, `src/ui/widgets_animated.py`, and the Task 1–3 changes.
- Verify: existing offline tests; exclude `tests/test_live_hardware.py` because it enumerates physical devices.

**Interfaces:**
- Consumes: completed Tasks 1–3.
- Produces: an offline verification result and reviewed, push-ready change set; no new runtime interfaces.

- [x] **Step 1: Review state propagation and resource lifetimes**

Trace settings save, main-window toggle, tray toggle, `_apply_config()`, `FloatingPetWidget.update_config()`, and device updates. Confirm hidden pet timers stop, popup rows are released, charging animations stop when their widgets hide, and icon caches remain capped at 128 UI icons, 32 tray icons, and 32 brand pixmaps.

- [x] **Step 2: Run offline regression and application tests**

Run: `.\.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_live_hardware.py`

Expected: all collected non-hardware tests pass. Do not execute live hardware enumeration.

- [x] **Step 3: Check patch formatting and final scope**

Run: `git diff --check` and `git status --short`; verify only task source/test files and approved design/plan docs are present.

- [x] **Step 4: Review current memory evidence without disrupting the running app**

Record that the currently installed v3.0.2 process measured 74.9 MiB private bytes / 116.9 MiB working set in the final read-only check. Do not terminate or restart that process. Report that timer work is reduced, but reaching the 50 MB goal cannot be claimed until the updated build is measured after the user launches it.

- [x] **Step 5: Push completed commits to origin/main**

The user previously requested GitHub delivery. Push the completed commits to `origin main`. Keep the existing v3.0.2 release/tag unchanged; its downloadable installer and portable archive were verified.
