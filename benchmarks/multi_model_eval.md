# JLC-VibeStudio 多模型接入与端到端可复现验证记录（AC-05 / AC-06）

> 参赛项目：**JLC-VibeStudio沉金艺术PCB生成Agent** (`#嘉立创EDA AI生态热身赛` · AI Agent 赛道)
> 最近实测时间（UTC）：`2026-12-30T03:52:22Z`（本地北京时间：`2026-12-30 11:52:22 CST`）
> 评测环境：`Darwin 25.2.0 (arm64)` · `Python 3.9.6` · `LCEDA-Pro 4.1.148`
> 诚信原则：本报告所有通过数据均由 `python3 benchmarks/run_eval.py` 真实跑通并留存校验回执；**未接入云端 API 配额的外部模型厂商一律如实标注「待立项过审/配额接入后补测」，绝不编造任何未实测成绩**。

---

## 一、评测总览与一键复现命令

- **Suite A（3 大官方参赛案例端到端 CLI 实测）**：**`3/3 PASS`**
- **Suite B（6 组 AC-05 自然语言改版与异常边界实测）**：**`6/6 PASS`**
- **总计端到端校验通过率**：**`9/9 (100% PASS)`**
- **JLCPCB DFM 校验通过**：`9/9`
- **`LCEDA-Pro 4.1.148 format validate`（`0 error / 0 warning`）**：`9/9`
- **总墙钟耗时**：`9987.4 ms`

```bash
# 1. 运行完整单元测试与集成测试
python3 -m unittest discover -s tests -v

# 2. 一键复现本报告全部 9 组端到端评测（实时写入 JSON 与 Markdown 记录）
python3 benchmarks/run_eval.py --write-json benchmarks/eval_results.json --write-md benchmarks/multi_model_eval.md
```

---

## 二、AC-06 多模型厂商接入与实测状态矩阵

| 厂商 (`provider`) | 目标模型 (`model`) | 鉴权环境变量 | 当前评测状态 | 3 大案例 (Suite A) | AC-05 边界 (Suite B) | `LCEDA-Pro` 0错率 | 实测时间 (UTC) | 说明 |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `openai` | `gpt-6.3-astra (Codex CLI, high)` | `(Codex Pro harness)` | **PASS (LIVE)** | **3/3** | **6/6** | **9/9 (`0e/0w`)** | `2027-01-02T05:30:57Z` | 纯模型推理实测（禁读源码/禁 shell，见 `live_runs/openai_codex_20270102.json`）；3 个徽章/挂件用例选用了更细 `pixel_pitch_mm=0.20`（仍 ≥0.15mm DFM 安全，全过校验），暴露出显式尺寸与默认精度描述可进一步消歧 |
| `gemini` | `gemini-antigravity (Google Antigravity)` | `(Antigravity host)` | **PASS (LIVE)** | **3/3** | **6/6** | **9/9 (`0e/0w`)** | `2027-01-02T05:31:00Z` | 同套 9 组输入实测（见 `live_runs/gemini_antigravity_20270102.json`）；端到端 Gerber DFM + USB-C 电学热安全 + `LCEDA-Pro 4.1.148` 校验全通 |
| `anthropic` | `claude-sonnet-4` | `ANTHROPIC_API_KEY` | **PENDING_API_QUOTA** | 待实测 | 待实测 | 待实测 | `N/A` | 待配额接入后补测（严禁伪造未实测分数） |
| `deepseek` | `deepseek-chat` | `DEEPSEEK_API_KEY` | **PENDING_API_QUOTA** | 待实测 | 待实测 | 待实测 | `N/A` | 待配额接入后补测（严禁伪造未实测分数） |
| `qwen` | `qwen-max` | `DASHSCOPE_API_KEY` | **PENDING_API_QUOTA** | 待实测 | 待实测 | 待实测 | `N/A` | 待配额接入后补测（严禁伪造未实测分数） |
| `offline-deterministic` | `rule-parser-v1` | `(none / zero-cost offline)` | **PASS** | 3/3 | 6/6 | 9/9 | `2026-12-30T03:52:22Z` | 本机确定性基线引擎实测（零 API Key 依赖，端到端 CLI + DFM + LCEDA-Pro 4.1.148 双重校验全通） |

### 实时多模型复现命令（2027-01-02 实跑归档）

```bash
# 复验 OpenAI (gpt-6.3-astra) 与 Google Gemini (Antigravity) 两家真实模型解析输出端到端制造合规性
python3 benchmarks/verify_live_models.py
# 结果写入 benchmarks/live_model_verification_results.json：
#   [LIVE] gemini: 9/9 PASS | LCEDA-Pro 4.1.148 0e/0w: 9/9 | 7645.7ms
#   [LIVE] openai: 9/9 PASS | LCEDA-Pro 4.1.148 0e/0w: 9/9 | 6849.8ms
```

> **真实跨模型差异记录（防造假实证）**：在完全隔离源码的盲测下，`openai` (`gpt-6.3-astra`) 对 `02_cyber_cat_badge`、`ac05_04_undersize_clamp`、`ac05_06_portrait_zero_led` 3 例主动选择了更精细的 `pixel_pitch_mm=0.20mm`（与显式尺寸时采用 `0.25mm` 的 `gemini` 与离线规则基线存在差异）；全部 3 例仍严格满足 `≥0.15mm` JLCPCB DFM 下限并通过 `LCEDA-Pro 4.1.148` `0 error / 0 warning` 校验。

> **跨模型接入复现协议**：其余外部模型厂商在配额接入后，均将使用与上述完全相同的 `benchmarks/live_runs/intent_parse_prompt.txt` 与 3+6 测试输入集，经同一套 `benchmarks/verify_live_models.py` 执行端到端校验并公开原始 JSON 与运行回执。

---

## 三、Suite A：3 大官方案例端到端 CLI 实测数据（确定性基线）

| 案例 ID | 尺寸 (mm) | 沉金占比 | 白丝印占比 | 背面 LED 回路（电阻 / 单路 / 总电流 / 功耗） | BOM/CPL | DFM | `LCEDA-Pro 4.1.148` 校验 | 图元数 | 端到端耗时 | 结论 |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `01_starry_night_lamp` | `90x90` | `7.77%` | `4.56%` | 6×Warm White (`180Ω` `C22829`, `11.11mA`/颗, 总 `68.67mA`, `22.22mW`) | **PASS** | **PASS** | PASS (`0e/0w`, `101ms`) | `1025` | `950.2 ms` | **PASS** |
| `02_cyber_cat_badge` | `50x50` | `18.38%` | `11.96%` | 无源（0 LED） | **N/A (无源)** | **PASS** | PASS (`0e/0w`, `139ms`) | `1637` | `1292.9 ms` | **PASS** |
| `03_maker_nfc_card` | `85x54` | `17.68%` | `10.46%` | 4×Cool White (`180Ω` `C22829`, `11.11mA`/颗, 总 `46.44mA`, `22.22mW`) | **PASS** | **PASS** | PASS (`0e/0w`, `276ms`) | `835` | `1313.8 ms` | **PASS** |

### 3 大案例可复现输入与 CLI 命令

- **`01_starry_night_lamp`**（星夜山峦沉金台灯板）：
  - 输入指令：`90x90mm 哑黑沉金星夜艺术台灯板，背面加 6 颗暖白 USB-C 5V 背光 LED`
  - 复现命令：`python3 src/vibestudio_cli.py --input examples/inputs/case1_starry_night.png --brief "90x90mm 哑黑沉金星夜艺术台灯板，背面加 6 颗暖白 USB-C 5V 背光 LED" --out /tmp/jlc_eval/01_starry_night_lamp --name StarryNight_DeskLamp`
- **`02_cyber_cat_badge`**（赛博萌猫沉金钥匙扣徽章）：
  - 输入指令：`把这只赛博宠物猫做成 50x50mm 精细哑黑沉金钥匙扣徽章`
  - 复现命令：`python3 src/vibestudio_cli.py --input examples/inputs/case2_cyber_cat.png --brief "把这只赛博宠物猫做成 50x50mm 精细哑黑沉金钥匙扣徽章" --out /tmp/jlc_eval/02_cyber_cat_badge --name CyberCat_Badge50`
- **`03_maker_nfc_card`**（极客硬件沉金名片）：
  - 输入指令：`85x54mm 硬件极客沉金名片，背面加 4 颗冷白 USB-C LED 氛围灯`
  - 复现命令：`python3 src/vibestudio_cli.py --input examples/inputs/case3_maker_card.png --brief "85x54mm 硬件极客沉金名片，背面加 4 颗冷白 USB-C LED 氛围灯" --out /tmp/jlc_eval/03_maker_nfc_card --name MakerCard_85x54`

---

## 四、Suite B：AC-05 对话式增量改版与异常边界实测矩阵

| 用例 ID | 测试类别 | 输入自然语言指令 | 解析结果（尺寸 / LED / 免费券） | 安全钳位与告警 | DFM | `LCEDA-Pro` 校验 | 耗时 | 结论 |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| `ac05_01_card_revision` | 增量改版（尺寸+冷白LED） | `85x54mm 极客名片，4颗冷白LED` | `85x54mm` / `4 LED (Cool White)` / 免费券:`是` | 无告警 | **PASS** | PASS (`0e/0w`) | `1191.0 ms` | **PASS** |
| `ac05_02_disable_backlight` | 增量改版（移除背光否定指令） | `90x90mm 哑黑沉金星夜台灯板，不要背光` | `90x90mm` / `0 LED (Warm White)` / 免费券:`是` | 无告警 | **PASS** | PASS (`0e/0w`) | `1104.2 ms` | **PASS** |
| `ac05_03_oversize_overled_clamp` | 异常边界（超限尺寸+超限LED安全钳位） | `260x180mm 巨幅沉金装饰画，加 24 颗暖白 USB-C LED` | `200x180mm` / `16 LED (Warm White)` / 免费券:`否` | width_mm clamped from 260 to 200 (allowed 25..200mm); led_count clamped from 24 to 16 (USB-C 5V safe limit 0..16); board size 200x180mm exceeds 100x100mm JLCPCB free coupon tier | **PASS** | PASS (`0e/0w`) | `1129.3 ms` | **PASS** |
| `ac05_04_undersize_clamp` | 异常边界（过小尺寸安全钳位） | `10x12mm 迷你沉金吊坠徽章` | `25x25mm` / `0 LED (Warm White)` / 免费券:`是` | width_mm clamped from 10 to 25 (allowed 25..200mm); height_mm clamped from 12 to 25 (allowed 25..200mm) | **PASS** | PASS (`0e/0w`) | `938.2 ms` | **PASS** |
| `ac05_05_english_amber_led` | 多语言指令（英文+琥珀金8颗LED） | `70x70mm matte black ENIG art coaster with 8 amber USB-C LEDs` | `70x70mm` / `8 LED (Amber Gold)` / 免费券:`是` | 无告警 | **PASS** | PASS (`0e/0w`) | `997.4 ms` | **PASS** |
| `ac05_06_portrait_zero_led` | 精度改版（精细模式+显式0颗LED） | `60x60mm 精细宠物肖像沉金挂件，0颗LED` | `60x60mm` / `0 LED (Warm White)` / 免费券:`是` | 无告警 | **PASS** | PASS (`0e/0w`) | `1052.8 ms` | **PASS** |

---

## 五、自动化安全断言清单（每次评测强制执行）

1. **RS-274X Gerber & DFM 断言**：必备 5 层（`GTL` / `GTS` / `GTO` / `GKO` / `DRL`）齐全、最小线宽/光圈 `≥ 0.15 mm`、板框闭合且无负坐标。
2. **沉金美学安全带断言**：顶层沉金露铜占比严格处于 `5.0%–45.0%`（防止暗背景误露铜），白色丝印占比 `≥ 2.0%`。
3. **原生 `.eprj3` / `.epcb2` 严格 Schema 断言**：调用官方 `LCEDA-Pro format validate` 二进制，强制要求 `ok == true`、`error == 0`、`warning == 0`。
4. **背面 USB-C 5V 硬件电学与热安全断言**：0603 限流电阻满足 50% 热降额（`≤ 50 mW`）、USB 2.0 总电流 `≤ 500 mA`、强制含 `J1` (`C165948`) + 双 `5.1kΩ` CC 下拉电阻 (`R_CC1`/`R_CC2`, `C23186`) + `100nF` 旁路电容 (`C1`, `C14663`) 与完整 `BOM_JLCPCB.csv` / `CPL_PickAndPlace.csv`。
5. **产物可移植性断言**：校验生成的 `build_manifest.json` 内不含任何本机绝对路径。

> 完整结构化评测日志见同目录 [`eval_results.json`](eval_results.json)。
