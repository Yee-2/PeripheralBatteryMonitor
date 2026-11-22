# 外设电量监控 · Peripheral Battery Monitor v2.0

一款轻量、高颜值、支持丰富交互动效与参数控制的 Windows 外设实时监控桌面程序，支持同时监控 **鼠标 / 耳机 / 键盘** 的电量，兼容 **蓝牙、2.4GHz 无线接收器、USB 有线** 三种连接模式，并已打包为独立 **Windows 图形化安装程序**，支持快捷方式、开机自启、托盘常驻与一键正规卸载。

---

## 安装与使用（推荐）

### 方式一：直接安装到 Windows 系统
下载或打开项目中的图形化安装包并双击运行：

- **[`dist\PeripheralBatteryMonitor_Setup.exe`](dist/PeripheralBatteryMonitor_Setup.exe)**

安装向导支持：
- 自定义安装目录（默认 `%LOCALAPPDATA%\Programs\PeripheralBatteryMonitor`，免管理员权限）
- 一键创建 **桌面快捷方式** 与 **开始菜单快捷方式**
- 配置 **开机自启动**（随 Windows 登录静默进入系统托盘）
- 注册至 Windows **设置 -> 应用 -> 已安装的应用**，可随时通过系统设置、开始菜单“卸载”或安装目录内 `Uninstall.exe` 干净卸载

安装向导静默参数（可选）：`/S`（静默安装）、`/D=<目录>`、`/NOSHORTCUTS`、`/NOAUTOSTART`、`/NORUN`。

### 方式二：免安装直接运行
直接运行构建目录中的主程序：
- `dist\PeripheralBatteryMonitor\PeripheralBatteryMonitor.exe`

---

## v2.0 核心特性

1. **双栏现代仪表盘与 60fps 交互动效**
   - 顶部实时监控脉搏点 + 全局状态摘要胶囊（在线设备数 / 最低电量 / 充电中计数）
   - 60fps 平滑扫动环形电量仪表盘、充电呼吸光环与进度条流光动画、自定义滑动开关、卡片入场渐显与底部悬浮 Toast 反馈提示
   - 支持 **深色（Glass Slate Dark）** 与 **浅色（Light Fluent）** 主题切换

2. **品牌高清 PNG 图标与个性化定制**
   - 内置 27+ 主流外设品牌高清矢量 PNG 徽标（`assets/brands/*.png`）与外设产品插画合成展示
   - 右键卡片或右侧面板支持为任意设备 **更换自定义本地图片图标**、**重命名别名**、**设置单设备独立低电量提醒阈值** 与 **置顶到系统托盘图标**

3. **设备硬件与系统级参数调节**
   - **Logitech 罗技（HID++ 2.0）**：实时读写鼠标硬件 **DPI**（支持快捷档位预设）与 **无线轮询回报率**（125 / 250 / 500 / 1000 Hz）
   - **MCHOSE 迈从（V9 Pro / X9 等）**：实时读写耳机硬件 **EQ 音效模式**（游戏模式 / FPS 竞技 / 音乐模式）
   - **Razer / SteelSeries / HyperX**：支持读取/调节 Razer DPI/回报率/亮度/休眠时间及 SteelSeries/HyperX 麦克风耳返监听、自动关机时长与语音提示
   - **全品牌通用 Windows 系统调节**：
     - **耳机（蓝牙 / 2.4G / 有线）**：精准匹配对应的 Windows 播放设备与麦克风端点，实时调节 **输出音量、输出静音、麦克风增益音量、麦克风静音**
     - **鼠标**：实时调节 **系统指针速度 (1–20)**、**提高指针精确度（鼠标加速）**、**滚轮单次滚动行数**
     - **键盘**：实时调节 **长按重复延迟** 与 **按键连发重复速率**

4. **全连接方式与主流品牌电池协议支持**
   - **蓝牙**：Windows 原生 PnP 蓝牙电量（Classic HFP 耳机/音响）+ BLE GATT `0x180F / 0x2A19`（BLE 鼠标/键盘/耳机）
   - **2.4GHz 无线接收器 & USB 有线**：Logitech (HID++ 2.0/1.0)、Razer (90-Byte HID)、MCHOSE (M-HUB `0xFF90`)、VGN / VXE / ATK / 达尔优 / 雷柏 (CompX CX52850)、SteelSeries、Corsair (VOID / Bragi)、HyperX、ASUS ROG、Sony PULSE 3D / DualSense、标准 HID Battery (`0x0006/0x0020`、`0x0084/0x0085`)；普通有线键盘/鼠标显示为“有线供电”

5. **Windows 系统托盘常驻与热插拔**
   - 关闭窗口自动隐藏到系统托盘后台实时监控，动态生成带电量百分比与色条的托盘图标
   - 监听 `WM_DEVICECHANGE` 热插拔事件即时刷新，无线设备短时休眠保留最近电量（最长 180 秒）

---

## 源码运行、测试与重新构建安装包

项目使用独立虚拟环境 `.venv`：

```powershell
# 运行源码主程序
.venv\Scripts\python.exe app.py

# 运行完整测试套件
.venv\Scripts\pytest.exe -v tests

# 生成品牌图标 + 打包应用 + 编译卸载程序 + 构建单一安装程序 PeripheralBatteryMonitor_Setup.exe
.venv\Scripts\python.exe build_exe.py
```
