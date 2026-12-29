# JLC-VibeStudio — AI 驱动沉金艺术电路板（PCB Art）× 原生 `.eprj3` 工程与 USB-C 背光硬件生成引擎

> 参赛话题：`#嘉立创EDA AI生态热身赛`
> 赛道：**AI Agent 赛道**（原生 `.eprj3`/`.epcb2` 导出 + `JLCEDA Pro 4.1.148` CLI 严格 0 错误校验 + 多模型兼容）
> 许可协议：MIT

## 项目亮点与核心价值

面向非硬件背景的 AI 创作者、独立产品经理与客制化硬件极客，**一句话自然语言指令 + 任意照片/插画/Logo**，自动输出**可直接上传嘉立创生产的高颜值沉金艺术电路板（哑黑阻焊 + 奢华沉金露铜 + 高对比白色丝印 + 可选背面 USB-C 5V 背光 LED 回路）**：

1. **三层艺术美学自动分离与 RS-274X Gerber 引擎**（`src/photo2pcb_art.py`）：自适应局部对比度 + 亮度底线过滤（杜绝暗夜背景误露铜），自动输出 `GTL`（顶层沉金铜）、`GTS`（顶层阻焊开窗）、`GTO`（顶层白丝印）、`GKO`（板框）、`DRL`（M3 钻孔）及高拟真 3D 哑黑沉金渲染预览图。
2. **原生嘉立创 EDA 专业版 `.eprj3` 工程直出**（`src/eprj3_exporter.py`）：自动生成可直接用嘉立创 EDA 专业版打开二次编辑的 `.eprj3` 文件夹工程（含 `D3_ATTRIBUTE` 哑黑板 + 沉金 3D 材质预设、矢量游程合并图元、M3 定位孔、背面丝印署名与底层供电走线），并通过 **`JLCEDA Pro 4.1.148` 官方 `format validate` 严格校验（`0 error / 0 warning`）**。
3. **背面 USB-C 5V 背光硬件回路与 JLCPCB 基础库 BOM/CPL 自动设计**（`src/backlight_led.py`）：自动计算 E24 标准限流电阻、校验 0603 电阻 50% 热降额（≤50mW）与 USB 2.0 电流安全（≤500mA）、自动配齐 USB-C PD 必备双 `5.1kΩ` CC 下拉电阻与 `100nF` 去耦电容，全部选用 **立创基础库器件（¥0 换料费）**，一键导出 `BOM_JLCPCB.csv` 与 `CPL_PickAndPlace.csv`。
4. **JLCPCB 工艺 DFM 体检 + 跨平台 CLI 桥接与多模型兼容**（`src/dfm_checker.py`、`src/cli_bridge.py`）：自动校验 ≥0.15mm 最小特征、100×100mm 嘉立创免费打样券尺寸合规，并兼容 Gemini / Claude / Codex / DeepSeek / Qwen 及零 Key 离线确定性模式。

---

## 3 大实测可运行案例（均已通过 DFM + JLCEDA Pro 4.1.148 严格 0 错误校验）

| 案例 1 · 星夜山峦沉金台灯板 (`90×90mm` + 6 LED) | 案例 2 · 赛博萌猫钥匙扣徽章 (`50×50mm` 0.20mm 精雕) | 案例 3 · 极客硬件沉金名片 (`85×54mm` + 4 LED) |
| :---: | :---: | :---: |
| ![Case 1](examples/showcase/01_starry_night_lamp/preview_3d_enig.png) | ![Case 2](examples/showcase/02_cyber_cat_badge/preview_3d_enig.png) | ![Case 3](examples/showcase/03_maker_nfc_card/preview_3d_enig.png) |
| DFM: **PASS** · `LCEDA-Pro`: **0 errors** (`1,025` records)<br>沉金 `7.77%` · 丝印 `4.56%` · `180Ω` / `68.7mA` | DFM: **PASS** · `LCEDA-Pro`: **0 errors** (`1,637` records)<br>沉金 `18.38%` · 丝印 `11.96%` · 无源徽章 | DFM: **PASS** · `LCEDA-Pro`: **0 errors** (`835` records)<br>沉金 `17.68%` · 丝印 `10.46%` · `180Ω` / `46.4mA` |

> 完整交互展台页面：克隆仓库后直接打开 `examples/showcase/index.html` 查看全部 3 组实测产物与指标。

---

## 快速开始与一键复现

```bash
# 1. 运行完整自动化测试（若本机已安装嘉立创 EDA 专业版，自动执行严格 format validate 校验）
python3 -m unittest discover -s tests -v

# 2. 一键重新生成并校验全部 3 个官方参赛案例（Gerber ZIP + .eprj3 + BOM/CPL + 3D 预览 + HTML 展台）
python3 examples/run_all_cases.py

# 3. 用你自己的图片和一句中文指令生成沉金艺术板
python3 src/vibestudio_cli.py \
  --input examples/inputs/case1_starry_night.png \
  --brief "90x90mm 哑黑沉金星夜艺术台灯板，背面加 6 颗暖白 USB-C 5V 背光 LED" \
  --out output_custom \
  --name MyCustomBoard
```

---

## 仓库目录结构

```text
jlc-vibestudio/
├── src/
│   ├── vibestudio_cli.py     # 统一端到端 CLI 入口（Brief -> Gerber + .eprj3 + BOM/CPL + 双重校验）
│   ├── photo2pcb_art.py      # 三层沉金/丝印自适应分层引擎、RS-274X Gerber 导出与 3D 渲染
│   ├── backlight_led.py      # USB-C 5V 背光硬件电路、E24 电阻选型、热降额校验与 JLCPCB BOM/CPL
│   ├── eprj3_exporter.py     # 原生 JLCEDA Pro .eprj3 / .epcb2 工程导出器（0 error 严格合规）
│   ├── dfm_checker.py        # JLCPCB Gerber 工艺规则与免费打样券合规校验
│   ├── cli_bridge.py         # 跨平台 LCEDA-Pro / EasyEDA-Pro CLI 检测与多模型指令路由
│   └── templates/            # v4.1.148 严格校验零错误最小工程模板（衍生自 easyeda-eprj3-skill, MIT）
├── examples/
│   ├── run_all_cases.py      # 一键构建 3 大实测案例 + 展台页
│   ├── inputs/               # 3 组原创零版权争议测试原图
│   └── showcase/             # 3 组实测 3D 预览、Gerber ZIP、.eprj3、BOM/CPL 与 index.html
└── tests/
    ├── test_pcb_art.py       # 图像分层与 Gerber/DFM 单测
    └── test_vibestudio.py    # 端到端链路、背光电学/热安全与 LCEDA-Pro CLI 严格校验集成测试
```

## 开源致谢

- 最小 `.epcb2`/`.eprj3` 层前导骨架参考并遵循 MIT 协议衍生自官方开源项目 [`easyeda/easyeda-eprj3-skill`](https://github.com/easyeda/easyeda-eprj3-skill)，并针对 `JLCEDA Pro v4.1.148` 严格 schema 完成了 10 项字段补齐以实现 `0 error / 0 warning` 零容错校验。
