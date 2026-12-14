# 嘉立创EDA专业版 CLI (`lceda-pro 4.1.128`) 开放 `eda.*` 接口清单

- **客户端版本**：嘉立创EDA(专业版) `4.1.128.eafc08c8`（`D:\EDA\lceda-pro\lceda-pro.exe`）
- **官方 Skill 路径**：`E:\Tools\jlceda-skill\SKILL.md`（`easyeda-api v1.0.3`）
- **CLI 核心命令**：
  - `lceda-pro doctor`：探测本地桥接端点与客户端版本
  - `lceda-pro open [--path <eprj3>] [--headless]`：打开工程或无头编辑器并返回 `sessionId`
  - `lceda-pro session list|close|abort`：管理编辑器会话
  - `lceda-pro invoke --session <id> --code-file <js>`：在编辑器命令空间执行 `eda.*` 异步脚本
  - `lceda-pro doc api|external|format`：实时查询 `eda.*` 接口签名与 `.eprj3` 格式定义
  - `lceda-pro format validate --file <esch2>`：校验 `.esch2`/`.epcb2` 源数据流

## 核心 `eda.*` 命名空间清单（120+ 类，62 枚举，70 接口）

| 命名空间前缀 | 核心属性示例 | 主要职责 |
| :--- | :--- | :--- |
| **`dmt_*`（文档树与工程）** | `eda.dmt_Project`、`eda.dmt_Board`、`eda.dmt_Schematic`、`eda.dmt_Pcb`、`eda.dmt_EditorControl`、`eda.dmt_Folder`、`eda.dmt_Panel`、`eda.dmt_SelectControl` | 工程创建/保存、板子管理、图页切换、视口缩放与截图 |
| **`sch_*`（原理图与仿真）** | `eda.sch_PrimitiveComponent`、`eda.sch_PrimitiveWire`、`eda.sch_PrimitivePin`、`eda.sch_PrimitiveBus`、`eda.sch_SimulationEngine`、`eda.sch_ManufactureData`、`eda.sch_SourceDocument` | 原理图器件/导线/引脚读写、网表与 BOM 导出、SPICE 仿真 |
| **`pcb_*`（PCB 与制造）** | `eda.pcb_PrimitiveLine`、`eda.pcb_PrimitivePad`、`eda.pcb_PrimitiveVia`、`eda.pcb_PrimitivePolygon`、`eda.pcb_Drc`、`eda.pcb_ManufactureData`、`eda.pcb_RayTracerEngine` | PCB 布线、焊盘/过孔、DRC 检查、Gerber/3D 导出 |
| **`lib_*`（元件库）** | `eda.lib_LibrariesList`、`eda.lib_Device`、`eda.lib_Symbol`、`eda.lib_Footprint` | 立创商城器件检索、符号与封装加载 |
| **`sys_*`（系统与文件）** | `eda.sys_FileSystem`、`eda.sys_FileManager`、`eda.sys_Timer`、`eda.sys_Log`、`eda.sys_Message`、`eda.sys_WebSocket` | 本地文件读写、定时器、日志导出与外部通信 |
