# 外设电量监控 · Peripheral Battery Monitor v3.0.4

一款轻量、高颜值、支持丰富交互动效与参数控制的 Windows 外设实时监控桌面程序，支持同时监控 **鼠标 / 耳机 / 键盘** 的电量，兼容 **蓝牙、2.4GHz 无线接收器、USB 有线** 三种连接模式，配备 **桌面宠物悬浮窗** 与 **图形化安装向导**（支持快捷方式、开机自启、托盘常驻与一键正规卸载）。

---

## GitHub 一键下载

- **方式一（推荐 · 直接下载 Windows 安装包）**：  
  👉 [**下载最新安装包 PeripheralBatteryMonitor_Setup.exe**](https://github.com/Yee-2/PeripheralBatteryMonitor/releases/latest/download/PeripheralBatteryMonitor_Setup.exe)
- **方式二（GitHub Releases 发行版页面 · 含安装版与免安装绿色压缩包）**：  
  👉 [**前往 GitHub Releases 最新版本页面**](https://github.com/Yee-2/PeripheralBatteryMonitor/releases/latest)（提供安装版、免安装版与 SHA256 校验文件）

---

## 安装与使用

### 方式一：安装到 Windows 系统（推荐）
下载并双击运行 `PeripheralBatteryMonitor_Setup.exe`：
- 自定义安装目录（默认 `%LOCALAPPDATA%\Programs\PeripheralBatteryMonitor`，免管理员权限）
- 一键创建 **桌面快捷方式** 与 **开始菜单快捷方式**
- 配置 **开机自启动**（随 Windows 登录静默进入系统托盘）
- 注册至 Windows **设置 -> 应用 -> 已安装的应用**，可随时通过系统设置、开始菜单“卸载”或安装目录内 `Uninstall.exe` 干净卸载

安装向导静默参数（可选）：`/S`（静默安装）、`/D=<目录>`、`/NOSHORTCUTS`、`/NOAUTOSTART`、`/NORUN`。

### 方式二：免安装直接运行
下载 [最新便携版压缩包](https://github.com/Yee-2/PeripheralBatteryMonitor/releases/latest/download/PeripheralBatteryMonitor_Portable_win64.zip)，解压后直接运行 `PeripheralBatteryMonitor.exe`。

---

## v3.0.4 核心特性

1. **桌面宠物形态电量悬浮窗（Desktop Pet）**
   - 置顶透明高 DPI 矢量赛博萌宠，按正常、低电量、充电、离线和休眠状态切换表情
   - 贴边自动收起时只显示紧凑电量条；每台无线设备都有分类图标和独立电量格，四边均支持收起，悬停电量条恢复桌宠
   - 单击弹跳、双击打开设备电量面板，并支持悬停目光反馈；面板中的设备入口可直达控制面板
   - 默认 **屏幕边缘贴靠（拖拽自动吸附最近边缘）**，支持切换 **固定位置**、**锁定位置防误拖**、关闭桌宠和自定义透明度/缩放
2. **商业级双栏界面与高 DPI 矢量图标体系**
   - 顶部实时监控脉搏点 + 全局状态摘要胶囊 + 桌宠开关 & 深/浅主题一键切换按钮
   - 60fps 平滑扫动环形表盘与就地 Diff 无闪烁刷新（自动/手动刷新进度条零回零跳动）
   - 支持 **深色（Glass Slate Dark）** 与 **浅色（Light Fluent）** 双主题
3. **防误触交互与「草稿暂存 + 保存按钮」事务机制**
   - 滑块、数字框、下拉框全面屏蔽页面滚动时的滚轮误触，滑块支持点击轨道直达定位
   - 设备硬件与系统参数修改均先暂存草稿并标示“待保存”，点击 **「保存并应用」** 后批量生效，支持 **「撤销更改」** 与切换设备未保存保护提醒
4. **全品牌完整硬件参数与系统级参数调节**
   - **Logitech 罗技（HID++ 2.0）**：DPI、125–8000Hz 回报率、SmartShift 滚轮切换、Hi-Res 平滑/反转滚轮、板载内存与配置档位、Fn 反转、背光/LIGHTSYNC、耳机耳返
   - **Razer 雷蛇（90-Byte HID）**：DPI/回报率/Chroma 亮度/休眠时间/低电量阈值真实回读，及灯光效果模式
   - **MCHOSE 迈从 & CompX 2.4G（VGN / VXE / ATK / 达尔优 / 雷柏 / Lamzu / Pulsar）**：迈从耳机 EQ 模式及扩展控制；CompX 鼠标 DPI、回报率、休眠时间、按键防抖、LOD 高度、Motion Sync 与直线修正
   - **SteelSeries / HyperX / Corsair / ASUS ROG**：耳返监听、自动关机时长、语音提示音、音量限制、灯光亮度、DPI/回报率/LOD 等完整支持
   - **全品牌通用 Windows 系统调节**：耳机输出/麦克风音量与静音、鼠标指针速度/加速/滚轮行数、键盘重复延迟/连发速率
5. **全连接方式与主流品牌电池协议支持**
   - **蓝牙**：Windows 原生 PnP 蓝牙电量（Classic HFP）+ BLE GATT `0x180F / 0x2A19`
   - **2.4GHz 无线接收器 & USB 有线**：Logitech、Razer、MCHOSE、CompX、SteelSeries、Corsair、HyperX、ASUS ROG、Sony、标准 HID Battery；普通有线键盘/鼠标显示为“有线供电”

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
