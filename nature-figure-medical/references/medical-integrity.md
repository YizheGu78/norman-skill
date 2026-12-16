# Biomedical integrity gate
- Image plates use original RGB/L/opaque RGBA files; unsupported bit depth, multipage files or transparency require an explicitly documented, scientifically approved display derivative. Do not silently normalize or select channels.
- The raw source and any display derivative must be linked; record crop, calibration, brightness/contrast, pseudocolor, stitching, reuse and quantification. The template accepts crop only, not pixel-altering transformations.
- Scale bars require measured um_per_px and length_um from acquisition metadata; no guessing from magnification. Flag absence where spatial scale is necessary.
- Exact and perceptual duplicate screening only flags candidates; legitimate reuse needs documented rationale; no claim of forensic verification.
- Western blots: preserve lanes, background and raw uncropped images, disclose splices; never invent or remove bands. Clinical images: de-identify locally and verify authorization.
- Quantitative panels: only supplied values; document n, biological/technical replicates, center, uncertainty, test, correction and comparison. Do not invent significance. Display raw points when available. Precomputed summaries are not statistical validation.
- Human review: verify tissue features, representative sampling, labeling, spatial scales, statistical interpretation and final physical-size legibility. Follow live journal requirements, including image integrity and AI disclosure.
