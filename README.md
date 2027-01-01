# 外设电量监控 · Peripheral Battery Monitor v3.2.0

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

## 界面预览（v3.2.0 Windows 原生实测截图）

| 浅色主题 · 蓝紫极简控制中心（含保存栏） | 深色主题 · 鼠标参数控制 |
| :---: | :---: |
| ![浅色主题主界面](docs/screenshots/v32r2_main_light_dirty.png) | ![深色主题主界面](docs/screenshots/v32r2_main_dark_mouse.png) |

| 无线耳机展示页 | 有线机械键盘展示页 |
| :---: | :---: |
| ![无线耳机展示页](docs/screenshots/v32r2_main_light_headset.png) | ![有线键盘展示页](docs/screenshots/v32r2_main_light_keyboard.png) |

| 白瓷猫桌宠 · 6 种动态表情与电量 | 托盘小尺寸验证（16/20/24px · 含插头图标） |
| :---: | :---: |
| ![白瓷猫桌宠](docs/screenshots/v32_pet_moods.png) | ![托盘小尺寸验证](docs/screenshots/v32r2_tray_sizes.png) |

| 托盘单击快捷面板（浅色 / 深色） | 设置中心（分组布局与托盘模式） |
| :---: | :---: |
| ![托盘快捷面板](docs/screenshots/v32_tray_quick_panel.png) | ![设置对话框](docs/screenshots/v32r2_settings_light.png) |

> *注：主界面展示的真实设备为 Logitech PRO X Wireless、MCHOSE V9 PRO 与 Jet75-II；电量历史趋势图为截图演示样本，正式运行仅记录本机真实历史数据（无内置演示数据）。*

---

## v3.2.0 全新视觉重构升级

1. **全新蓝紫猫耳程序图标（9 尺寸 ICO）**
   - 统一使用 `assets/app_icon_v32.png` 生成 `assets/app_icon.ico`，完整覆盖 `16 / 20 / 24 / 32 / 40 / 48 / 64 / 128 / 256 px`
   - 同步覆盖桌面快捷方式、开始菜单、任务栏、窗口标题栏、安装程序与卸载程序
2. **动态系统托盘图标与快捷面板**
   - 新增 6 种动态状态（正常绿格 / 中等橙格 / 低电红格 / 充电闪电 / 有线插头 / 未知短横 · 离线叉号）
   - 自动识别 Windows 深色/浅色任务栏并适配外壳配色，重点优化 16px / 20px 清晰度
   - 支持 **4 种托盘显示模式**：智能模式（默认）、纯数字模式、设备图标模式、品牌图标模式
   - 单击弹出轻量级设备电量快捷面板（点击外部自动收起，点击设备直达控制页）；双击打开主界面；右键菜单快速切换模式、主题与桌宠
3. **全新白瓷猫默认桌面宠物**
   - 替换为 `assets/pet_cat_v32.png` 透明高清素材，腹部暗色屏动态绘制分段电量格与居中百分比（零裁切）
   - 支持开心、正常、充电、低电担忧、休眠闭眼、离线等表情状态及眨眼/呼吸/点击弹跳反馈
   - 完整保留拖拽、贴边收起、极简电量条、锁定位置、缩放、透明度及低功耗模式
4. **Indigo-Blue 主界面与交互重构**
   - 全新蓝紫主色（`#4645EB` / `#6D6CFF`），默认清新浅色主题（`#EEF0FA` 侧边栏 + `#FFFFFF` 主面板），并同步深靛蓝深色主题
   - 左侧栏新增底部「桌宠」快捷开关卡片；设备卡片升级分段式电量图标与柔和薰衣草选中态
   - 右侧控制区升级大号百分比 Hero 卡片、滑块联动数字步进器（`-/+`）；**底部保存操作栏未修改时自动隐藏**，修改参数后平滑呈现「已修改 N 项 | 撤销 | 保存更改」
5. **实测表现（v3.2.0 R2 Windows 原生 Qt）**
   - 自动化回归测试：**76 项全部通过**（`pytest -q tests --ignore=tests/test_live_hardware.py`）
   - 首次可交互时间：**`277.2 ms`**（对比 v3.1.0 的 `352.6 ms` 提速约 **21.4%**）
   - 静置平均 CPU：**`0.000%`**，缓存设备切换 **`15.49 ms`**
   - 已验证 `16 / 20 / 24 px` 托盘清晰度（有线模式改用插头图标）及 `125% / 150%` DPI 缩放

---

## v3.1.0 核心升级

1. **状态语义统一与误判修复（P0）**
   - 修复无线/蓝牙设备电量为 `None` 时在卡片与桌宠面板中被误显示为“有线”的问题
   - 统一主界面、设备卡片、控制面板、系统托盘、桌宠弹窗与极简电量条的状态逻辑（真实百分比 / `0%` 低电量警示 / `电量未知` / `有线供电` / `休眠中 · 缓存电量` / `离线`）
2. **连接稳定性、线程安全与性能（P0 / P1）**
   - 新增设备级 `RLock` I/O 协调锁，避免后台扫描与参数控制读写同时争抢同一 HID 设备
   - HID 枚举短 TTL 缓存 + 并发扫描请求合并，减少重复硬件枚举与刷新积压
   - BLE GATT 新增固件版本（`0x2A26`）读取与指数退避重试机制，降低异常设备拖慢轮询的风险
   - 跨后端合并保留电压、固件版本、信号强度等元数据；支持后台节能与低功耗动效模式
   - 设备卡片增加渲染签名短路，避免无变化轮询触发多余重绘
3. **主界面详情、历史续航与智能提醒（P1 / P2）**
   - 右侧详情面板升级为「参数控制 / 电量历史 / 设备信息」三标签布局
   - 本地电量历史记录（`battery_history.json`，14 天自动清理与节流写入），内置 24 小时 / 7 天平滑趋势图与悬停读数
   - 续航估算仅在有效放电样本充足时展示，否则诚实提示“数据积累中”
   - 智能通知支持充满电、断开、重连提醒（冷却防抖）与自定义免打扰时段（支持跨午夜）
4. **设备管理与配置备份（P2）**
   - 支持设备列表搜索、常用设备置顶、手动上下排序、隐藏与一键恢复
   - 设置页支持配置导出、导入与恢复默认；设备诊断报告支持默认脱敏导出（隐藏 MAC 与序列号）
   - 桌宠支持低功耗模式、指定设备子集过滤及极简电量条横/纵方向切换

---

## 实测性能基准（Windows 原生 Qt · 20 逻辑核心 · 真实后台轮询）

每个场景连续采样 ≥ 120 秒（累计 29 次真实 USB HID 硬件扫描）：

| 场景 | 采样时长 | 扫描次数 | 平均 CPU（系统总） | 峰值 CPU | 内存变化 (RSS) |
|---|---:|---:|---:|---:|---:|
| 主窗口显示 + 15s 真实轮询 | 120.0 s | 8 | `0.037%` | `0.094%` | `127.55 → 134.15 MB` |
| 隐藏至托盘（无桌宠）+ 15s 轮询 | 120.0 s | 8 | `0.010%` | `0.031%` | `134.16 → 134.26 MB` |
| 托盘 + 桌宠（标准）+ 15s 轮询 | 120.0 s | 9 | `0.014%` | `0.063%` | `134.50 → 123.08 MB` |
| 托盘 + 桌宠（低功耗 27s）+ 轮询 | 125.0 s | 4 | `0.007%` | `0.047%` | `122.59 → 123.99 MB` |

- 首次可交互时间：**`352.6 ms`**（目标 ≤ 2,000 ms）
- 缓存设备平均切换：**`6.08 ms`**（目标 ≤ 150 ms）

### 当前实测设备兼容性（只读验证）

| 设备 | 连接方式 / 协议 | 电量与状态 | 可读参数 |
|---|---|---|---|
| **Logitech PRO X Wireless** | 2.4G / HID++ 2.0 `0x1004` | 实时百分比、休眠缓存与名称保留 | DPI、回报率、板载模式、配置档位 + 3 项系统鼠标参数（7/7） |
| **MCHOSE V9 PRO** | 2.4G / M-HUB `0xFF90` | 实时百分比、已充满状态 | 硬件 EQ 模式 + 输出/麦克风音量与静音（5/5） |
| **MCHOSE Jet75-II** | USB 有线直连 | 准确识别为「有线供电」 | 系统重复延迟与连发速率（2/2；厂商灯光协议待确认） |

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

---

## 开源许可证 / License

本项目中由维护者拥有版权的源代码采用 [GNU General Public License v3.0（GPL-3.0-only）](LICENSE) 发布。使用、修改及再分发时请遵守该许可证。第三方依赖、品牌商标及第三方素材不因此改变授权，其权利仍归各自权利人，并适用其原有许可条款。

The project’s original source code is licensed under [GPL-3.0-only](LICENSE). Third-party dependencies, trademarks, and third-party assets remain subject to their respective rights and license terms.
