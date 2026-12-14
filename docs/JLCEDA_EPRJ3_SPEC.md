# 嘉立创EDA专业版 `.eprj3` 工程格式规范（实测分析）

基于 **嘉立创EDA(专业版) `4.1.128`** 与 `lceda-pro doc format` / `lceda-pro format validate` 实测整理。

## 1. 归档目录结构

`.eprj3` 本质为标准 ZIP 归档（或双向同步文件夹工程），典型内部结构如下：

```text
<project>.eprj3 (ZIP)
├── project.json                 # 工程元数据（title/friendlyName、edaVersion、uuid 等）
├── SHEET/
│   ├── 1.esch                   # 经典 JSON 对象格式原理图（或 JSONL）
│   └── <sheet_uuid>/1.esch2     # 新版专业版 JSON-Lines 记录流格式原理图
└── PCB/
    └── <pcb_uuid>/1.epcb2       # 新版专业版 JSON-Lines 记录流格式 PCB
```

## 2. 原理图数据两种主流载荷形态

1. **结构化 JSON 对象（`.esch`）**：顶层包含 `components` 数组与可选 `nets` 字典，每个器件含 `designator`、`value`、`footprint`、`lcsc_part`、`pins`、`pin_functions`。
2. **JSON-Lines 记录流（`.esch` / `.esch2`）**：每行一条独立 JSON 记录，常见记录形态：
   - `{"type": "DOCHEAD", ...}` 或 `["DOCHEAD", {...}]`
   - `["COMPONENT", {"designator": "U2", "value": "NE555DR", ...}]`
   - `{"type": "COMPONENT", ...}`

## 3. `scripts/eprj3_parser.py` 兼容策略

- 扫描 `SHEET/**/*.esch`、`SHEET/**/*.esch2` 与 `schematic/*.json`（兼容子目录嵌套）。
- 同时支持标准 JSON 对象与 JSON-Lines 记录流（对象型 `{"type": "COMPONENT", ...}` 与数组型 `["COMPONENT", {...}]`）。
- 保留 Zip Slip 路径遍历防御与中文异常提示。
