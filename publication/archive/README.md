# Publication Archive (`publication/archive/`)

This directory stores **generated** submission artifacts (such as `.docx` manuscript exports) produced from the authoritative Markdown sources in `publication/manuscript/`.

## Rules

- **Separation from Authoritative Sources**: Do not edit `.docx` files directly as a primary source. Fix any content, equation, table, or reference issues in `publication/manuscript/manuscript.md` and `publication/manuscript/references.bib`, then re-run the build script.
- **Pre-Export Gate**: `.docx` exports should only be generated after blocking issues in [`../review/issues_register.md`](../review/issues_register.md) are resolved.
- **Provenance**: Record each generated artifact's build command, source commit SHA, and validation check in [`../review/revision_history.md`](../review/revision_history.md).
