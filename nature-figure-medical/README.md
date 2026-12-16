# Nature Figure Medical
独立医学科研绘图 Skill，参考 Nature Figure，并复用其 Apache-2.0 审计代码。默认 Python，本地生成，不需要图像 API。
 
## 安装
从本分支复制完整 nature-figure-medical 文件夹到 Codex 技能目录（例如 ~/.agents/skills/ 或你的 Codex 安装配置指定的 skills 目录）。在终端运行：
 
    python -m pip install -r nature-figure-medical/requirements.txt
 
使用 $nature-figure-medical 并给出明确的图片、CSV 和组图任务。可直接复制 examples/spec.json 修改（示例数据文件需自行提供）。
 
    python nature-figure-medical/scripts/medical.py inventory spec.json --out figure_out
    python nature-figure-medical/scripts/medical.py render spec.json --out figure_out
 
输出 PDF、SVG、PNG、TIFF、预览、provenance.json、status.json 和原版 QA 报告。读取 status.json 和必要的异常报告，避免重复读取大图。最终由研究人员核对医学事实、统计、原图、比例尺及期刊要求。复杂机制图和 R 工作流回退到原版，不宣称模板覆盖所有图型。
 
## 原版统计图模板
可直接运行 `python nature-figure-medical/scripts/plot_templates.py --help`，复用 volcano、ROC、dotplot、marginal、paired 五类模板。具体 CSV 参数见 `references/template-catalog.md`；最终仍需执行原版 QA。混合组图中的可编辑统计图优先使用 medical.py，复杂排版走自定义路线。

## Token 优化
固定 spec、参数化模板、缓存缩略图、批量审计、短日志、按需加载文档；不缓存最终审计，不降低输出分辨率，不自动修饰原始医学图像。未实测 Token 或审美等价性，需用真实组图基准对照。
