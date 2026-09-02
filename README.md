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

**当前阶段**：赐福开口 — Quin 味道（文字 + 朗读，先打动自己）

## 快速开始

### 1. 配置 API Key

```bash
cp config.local.yaml.example config.local.yaml
# 编辑 config.local.yaml，填入 DeepSeek API Key
```

### 2. macOS / Linux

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

### P2 操作说明

| 操作 | 效果 |
|------|------|
| **左键点击赐福光点** | 打开三档菜单（点拨 / 解释 / 救急） |
| **Alt+G** | 同上（可配置，见 `config.yaml` → `hotkey`） |
| **选择对象 + 寻求低语** | 调用 DeepSeek 生成真实回答 |
| **附带截图** | 提交时截取主屏并随请求发送（需 `vision_enabled: true`） |
| **战斗中** | 回复限制为最多 2 句，极简可执行 |
| **朗读** | 生成后用中文神经 TTS 读出低语（可关） |
| **轻提醒** | 长时间无操作会说一句；同一 Boss 战斗中连问 3 次会补一句（可关） |
| **拖拽光点** | 移动窗口位置（自动保存） |
| **鼠标悬停文字** | 暂停淡出 |
| **右键点击光点** | 退出 |
| **Esc** | 关闭菜单 |

上次选择的区域/Boss 会自动记住（`config.local.yaml` → `preferences.last_topic_id`）。

### macOS 热键权限

全局热键（pynput）需要 **系统设置 → 隐私与安全性 → 辅助功能** 中允许运行 GraceGuide 的终端或 Python。

### P3-A 对比测试

```bash
python tests/run_persona_compare.py
```

输出：`logs/persona_compare_p3.json` 与 `logs/persona_compare_p3.md`。

## 会话日志

每次「寻求低语」会自动写入 `logs/whispers.jsonl`（已在 `.gitignore`，不会进 Git）。

每条记录包含：
- 询问：模式、对象、问题、是否截图/战斗中
- 配置：模型、temperature、max_tokens（不含 API Key）
- 检索上下文、原始回答、最终低语
- 耗时与状态

可在 `config.local.yaml` 关闭：

```yaml
logging:
  enabled: false
```

## 配置参考

```yaml
hotkey:
  enabled: true
  modifiers: ["alt"]   # macOS 可用 ["cmd"]
  key: "g"

screenshot:
  enabled: true
  max_width: 1280

tts:
  enabled: true
  voice: "zh-CN-YunxiNeural"
  rate: "+8%"

soft_nudge:
  enabled: true
  idle_seconds: 240

llm:
  vision_enabled: true   # 关闭则仅文本，不发送截图
```

## 技术栈

- Python 3.11+ / PyQt6
- pynput（全局热键）+ mss（截图）+ edge-tts（朗读）
- 法环知识库 RAG + DeepSeek V4 Flash
- 屏幕截图 + 外部 overlay（非侵入，不读内存）

## 许可证

待定
