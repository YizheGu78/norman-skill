---
name: nature-figure-medical
description: Create or revise publication-quality biomedical multi-panel figures, histology, microscopy, Western blot, clinical imaging, medical AI, quantitative evidence and editable mechanisms with token-efficient local rendering and provenance. Use for 医学组图、病理染色、免疫荧光、WB、医学科研绘图.
---

# Nature Figure Medical (independent adaptation)

Default Python; respect explicitly requested R by routing to the original nature-figure skill, not mixing backends. No network or AI image calls by default.

## Route
1. For a new figure, establish the research claim, evidence role of each panel, group order, journal/physical dimensions and source data. Ask only for information that cannot be inferred safely. For complex new compositions read references/multipanel-evidence-architecture.md; for simple approved layouts reuse spec.json. Never infer biological meaning, calibration, statistical tests or sample sizes.
2. **Template:** for image plates, histology, fluorescence, blots, clinical images, medical AI grids, bars/points/lines/heatmaps, write or update a JSON spec using examples/spec.json and references/spec.md. Use a single local command: python scripts/medical.py render spec.json --out figure_out. All files remain local; use only the explicit input paths. Do not scan unrelated folders.
3. **Original statistical templates:** for standalone volcano, ROC, dot plot, marginal distribution and paired plots, load references/asset-adaptation.md and references/template-catalog.md and reuse scripts/plot_templates.py with real CSV input (never --demo). Run source, font and collision audits on the generated output; if multi-panel, also use the original render-time alignment gate before delivery. For inclusion in a mixed plate, preserve editable axes via custom Matplotlib composition rather than rasterizing vector charts.
4. **Revision:** reuse spec.json and source mapping; change only affected fields. For layout-only revisions use inventory/contact sheet rather than re-reading full inputs. Inspect originals when needed for scientific interpretation. Never reuse QA on changed output; the render command reruns full automated checks.
5. **Creative:** for complex evidence layouts not expressible by the grid, use custom Python source and the original QA scripts; read only the matching design references. Editable SVG mechanism/architecture: read references/vector-schematic-workflow.md and vector-schematic-style-rules.md, then run audit_svg_schematic.py. For AI-generated conceptual illustrations use original nature-figure AI policy workflow; never generate experimental evidence. Confirm submission eligibility and human scientific review. Do not generate/edit experimental image content.
6. Before final delivery read references/medical-integrity.md; for a novel layout, submission or uncertain QA read references/qa-contract.md. Inspect all panels and complete figure at intended physical size; review WARNs individually. Open compact preview first; inspect full-resolution crops and source images for medical details. Automated PASS is not scientific or visual approval. Check target journal's current official requirements.

## Execution rules
- Preserve raw files, aspect ratios, actual scale calibration, original pixel values (no selective enhancement), traceable crop coordinates, group order and source data.
- Use deterministic templates and structured spec instead of writing plotting code from scratch. Use the same render command for revisions; inventory caches only thumbnails keyed by source content, never final QA.
- Read status.json and only relevant exceptions; full QA logs remain on disk. No repeated broad file reads or verbose console logs. Don't bypass failed audits or lower thresholds to obtain PASS.
- Deliver spec, PDF/SVG, high-DPI raster, provenance, QA reports and review notes. A failed/not-auditable check blocks submission-ready claims. Never upload patient images or sensitive information without authorization.
