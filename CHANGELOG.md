# Changelog

Each release is archived on Zenodo with its own version DOI; [10.5281/zenodo.23815210](https://doi.org/10.5281/zenodo.23815210) always resolves to the latest. From v1.2.0 on, one release a month goes out with the [AI Text Rendering Leaderboard](https://aifont.ai/blog/ai-text-rendering-leaderboard), computed from the same export.

## v1.2.0 (2026-12-01)

November 2026 data, exported from the ledger on 2026-12-01 09:25 JST (last image generated 2026-11-30 14:17 UTC).

- 13,968 images across 422 lettering styles (v1.1.1: 11,115 images, 314 styles). 13,594 have a text verdict.
- Native Arabic review: results from 26 more batches (AR-002 to AR-033, not all of them) are merged, 1,071 submitted answers from 9 reviewers in all. Where the native speakers are sure and agree, their call decides `text_verdict`. Their answers are in `audits/<batch>/results.csv`.
- 1,535 images have been reviewed by a person (v1.1.1: 753). Most new non-Arabic verdicts are still from the AI reviewer only (`human_reviewed: false`).
- Seedream 5.5 appears for the first time, in a 60-image control test (`"purpose": "control"`). It is not in the accuracy table.
- `scripts/build_dataset.py`: rows whose text fields contain a line break are now joined before parsing, and an export that ends in a half row stops with an error instead of dropping it.

## v1.1.1 (2026-11-09)

README only: how native review works and how to join. No data changes.

## v1.1.0 (2026-11-08)

11,115 images across 314 lettering styles. Native Arabic review of batch AR-001 (291 images) merged. 75 small native review batches opened.

## v1.0.0 (2026-10-30)

First release: 2,495 images, 66 lettering styles, five models, eight languages.
