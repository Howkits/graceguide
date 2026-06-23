# GraceGuide（赐福指引）

> 只属于褪色者的赐福低语——在你开口之前，它不会替你做决定。

面向《艾尔登法环》玩家的游玩中 AI 陪伴工具。以「赐福指引」为交互隐喻，提供短、准、克制、防剧透的法环专属帮助。

## 文档

| 文档 | 说明 |
|------|------|
| [docs/PRD.md](./docs/PRD.md) | 产品需求文档（定位、竞品、功能、路线图） |
| [docs/MVP.md](./docs/MVP.md) | MVP 执行规格（功能清单、测试集、里程碑） |
| [docs/PERSONA.md](./docs/PERSONA.md) | 人格与 Prompt 规范 |

## 状态

**当前阶段**：P0 — 赐福悬浮窗形态验证

## 快速开始（P0）

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./run.sh
```

### Windows

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m src.main
```

或双击 `run.bat`（需先创建 `.venv` 并安装依赖）。

### P0 操作说明

| 操作 | 效果 |
|------|------|
| **左键点击赐福光点** | 显示下一条占位低语（12 秒后淡出） |
| **拖拽光点** | 移动窗口位置（自动保存） |
| **鼠标悬停文字** | 暂停淡出 |
| **右键点击光点** | 退出 |

验收标准：长时间游玩时愿意常开，不遮挡关键 HUD。

## 技术栈（计划）

- Python 3.11+ / PyQt6
- 法环知识库 RAG + LLM API
- 屏幕截图 + 外部 overlay（非侵入，不读内存）

## 许可证

待定
