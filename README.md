# JLC-VibeStudio — AI 驱动沉金艺术电路板（PCB Art）自动分层与 DFM 可制造性校验引擎

> 参赛话题：`#嘉立创EDA AI生态热身赛`
> 赛道：AI Agent 赛道（开源原生引擎 + `easyeda-cli` 驱动 + 多模型兼容性验证）
> 许可协议：MIT

## 项目定位与核心价值

面向非硬件背景的 AI 创作者、独立产品经理与客制化设计师，将任意照片、名画、萌宠、二次元插画或品牌 Logo 一句话自动转化为**可直接上传嘉立创生产的高颜值沉金艺术电路板（哑黑阻焊 + 奢华沉金露铜 + 高对比白丝印 + 可选 USB 背光灯板 / NFC 线圈）**，并提供：

1. **三层艺术美学自动分离引擎（`src/photo2pcb_art.py`）**：基于自适应亮度/边缘/人物主体分层算法，自动分配「哑黑阻焊底色 / 沉金露铜高光区（TopCopper + TopSolderMask 开窗）/ 白色丝印精细线条（TopSilkscreen）」，直接导出标准 RS-274X Gerber + Excellon 钻孔包与高拟真 3D 哑黑沉金预览渲染图。
2. **嘉立创工艺 DFM / DRC 自动体检与自修复模块（`src/dfm_checker.py`）**：自动核验最小线宽/线距（≥0.15mm）、丝印最小字宽/线宽、沉金露铜与板框安全边距（≥0.3mm）、100×100mm 免费打样尺寸合规及阻焊开窗完整性。
3. **嘉立创 EDA 专业版 CLI（`lceda-pro`）桥接与多模型评测套件（`src/cli_bridge.py` & `benchmarks/`）**：兼容 `easyeda-cli` 生成可二次编辑的 `.eprj3` 工程，并提供跨模型统一可复现测试样例。

## 快速运行与复现

```bash
python3 -m unittest discover -s tests -v
python3 src/photo2pcb_art.py --input tests/sample_starry.png --out output_demo --width-mm 95 --height-mm 95
```

## 验收与迭代路线图

- [x] Day 1（2026-12-29）：开源架构立项、三层沉金/丝印自适应图像分层引擎、标准 RS-274X Gerber 导出器、3D 哑黑沉金渲染预览器与自动化单测全通
- [ ] Day 2：集成嘉立创 EDA 专业版 macOS ARM64 CLI（`lceda-pro`）自动写入 `.eprj3` 原生工程与导出 STEP 3D 模型
- [ ] Day 3：新增 USB-C 5V 背光 LED 阵列自动排布 + 限流电阻原理图生成与 DFM 闭环校验
- [ ] Day 4：接入多模型兼容测试套件（Gemini / Codex / DeepSeek / Qwen）并录制完整实机演示视频
