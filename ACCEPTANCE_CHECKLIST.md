# JLC-VibeStudio 目标验收表（Acceptance Checklist）

> 参赛项目：**JLC-VibeStudio沉金艺术PCB生成Agent**
> 参赛赛道：**AI Agent 赛道（Agent / Skill / Workflow）**
> 参赛话题：`#嘉立创EDA AI生态热身赛`
> 仓库地址：`https://github.com/linchenglong/jlc-vibestudio`

---

## 一、立项目标逐项验收清单

| 编号 | 验收维度 | 立项承诺目标 | 验收方法与复现命令 | 预期可核验结果 | 当前状态 |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **AC-01** | 三层美学分离与 RS-274X Gerber 直出 | 输入任意 PNG/JPG 图像 + 自然语言需求，自动输出顶层沉金露铜 (`GTL`)、顶层阻焊开窗 (`GTS`)、顶层白丝印 (`GTO`)、板框 (`GKO`)、M3 定位孔 (`DRL`) 及高拟真哑黑沉金 3D 预览图 | `python3 examples/run_all_cases.py` | 3 大实测案例全部输出完整 `Gerber_*.zip` 与 `preview_3d_enig.png`，暗背景无误露铜（沉金占比 7%–20%） | **已实现并实测通过** |
| **AC-02** | 原生嘉立创 EDA 专业版 `.eprj3` 导出与零错校验 | 自动生成包含 `D3_ATTRIBUTE` 哑黑沉金材质、矢量游程合并图元、M3 定位孔及底层走线的原生 `.eprj3` 文件夹工程，并通过官方 `LCEDA-Pro format validate` 校验 | `python3 -m unittest discover -s tests -v` | 3 大案例与集成测试全部通过 `JLCEDA Pro v4.1.148` 官方 `format validate`：**`0 error / 0 warning`** | **已实现并实测通过** |
| **AC-03** | 背面 USB-C 5V 背光硬件回路与立创基础库 BOM/CPL | 自动计算 E24 限流电阻、执行 0603 电阻 50% 热降额（≤50mW）与 USB 2.0 电流上限（≤500mA）、自动配齐双 `5.1kΩ` CC 下拉电阻与 `100nF` 去耦电容，全选立创基础库器件并导出 BOM/CPL | `python3 -m unittest tests/test_vibestudio.py -v` | 自动输出 `BOM_JLCPCB.csv` 与 `CPL_PickAndPlace.csv`；Case 1 (`180Ω / 68.67mA / 22.22mW`) 与 Case 3 (`180Ω / 46.44mA / 22.22mW`) 全部通过电学与热安全断言 | **已实现并实测通过** |
| **AC-04** | JLCPCB 生产工艺 DFM 体检 | 自动检查最小线宽/特征（≥0.15mm）、板框闭合、钻孔规格及 `100×100mm` 嘉立创免费打样券尺寸合规性 | `python3 src/vibestudio_cli.py --input ... --brief ... --out ...` | `dfm_report.passed == true`，`errors == []`，所有案例输出可追溯的 `build_manifest.json` | **已实现并实测通过** |
| **AC-05** | 对话式增量改版与异常处理 | 支持在自然语言指令中动态变更板卡尺寸、LED 颗数、色温与精度，并对超限尺寸/非法 LED 数量执行安全钳位与告警 | `python3 benchmarks/run_eval.py`（Suite B 6 组改版/异常边界实测） | 自动重算板框、BOM 数量、限流电阻与 `.eprj3` 坐标，执行安全钳位并输出告警，6/6 用例通过 DFM + `LCEDA-Pro 4.1.148` 0错校验 | **已实现并实测通过（6/6 PASS）** |
| **AC-06** | 多模型厂商接入与可复现验证记录 | 以同一版本与同一组 3 案例测试集，对多家主流模型厂商执行实测并公开模型名称/版本、输入指令、运行命令与验证日志 | `python3 benchmarks/run_eval.py` + `python3 benchmarks/verify_live_models.py`（见 [`benchmarks/multi_model_eval.md`](benchmarks/multi_model_eval.md)） | **2 家真实全球模型厂商 + 离线确定性基线全部 9/9 PASS**（`OpenAI gpt-6.3-astra` 9/9、`Google Gemini Antigravity` 9/9、`offline-deterministic` 9/9，`DFM` 与 `LCEDA-Pro 4.1.148 0e/0w` 全通；另 3 家云端 API 诚实标注待配额） | **已完成（2 家真实模型+基线 9/9 通过）** |
| **AC-07** | 项目演示视频 | 录制清晰完整的功能演示视频，展示真实输入、命令行/Agent 运行、嘉立创 EDA 专业版实机打开 `.eprj3` 工程与 3D 预览、以及改版与异常处理 | 提交期附上公开可访问视频链接（含 `#嘉立创EDA AI生态热身赛`） | 评审期间可无障碍观看并一一对应上述验收项（已完成 `93.65s` 1080p 实机演示成片 `jlc_vibestudio_demo.mp4`，逐帧验收通过，待公开上传挂链） | **演示视频已录制完成（待公开挂链）** |

---

## 二、3 大实测案例实跑基线（2026-12-30 复现验证）

| 案例名称 | 物理尺寸 | 背面 LED 回路 | 沉金占比 | 白丝印占比 | JLCPCB DFM | `LCEDA-Pro 4.1.148 format validate` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `01_starry_night_lamp`（星夜山峦台灯板） | `90×90 mm` | 6 颗暖白 LED (`180Ω`, `68.7mA`) | `7.77%` | `4.56%` | **PASS** | **PASS (`0 error / 0 warning`, `1,025` records)** |
| `02_cyber_cat_badge`（赛博萌猫徽章） | `50×50 mm` | 无源（0 LED） | `18.38%` | `11.96%` | **PASS** | **PASS (`0 error / 0 warning`, `1,637` records)** |
| `03_maker_nfc_card`（极客硬件沉金名片） | `85×54 mm` | 4 颗冷白 LED (`180Ω`, `46.44mA`) | `17.68%` | `10.46%` | **PASS** | **PASS (`0 error / 0 warning`, `835` records)** |
