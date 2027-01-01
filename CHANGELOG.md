# Changelog

Each release is archived on Zenodo with its own version DOI; [10.5281/zenodo.23815210](https://doi.org/10.5281/zenodo.23815210) always resolves to the latest. From v1.2.0 on, one release a month goes out with the [AI Text Rendering Leaderboard](https://aifont.ai/blog/ai-text-rendering-leaderboard), computed from the same export.

## v1.3.0 (2027-01-01)

December 2026 data, exported from the ledger on 2027-01-01 10:04 JST (last image generated 2026-12-30 13:56 UTC).

- 14,417 images across 453 lettering styles (v1.2.0: 13,968 images, 422 styles). 13,944 have a text verdict. All 449 new images ask for text in Latin letters, and only an AI reviewer has checked them.
- Native Arabic review: results from 2 more batches (AR-017, AR-021) are merged, 60 answers. One verdict changed because of them: record 10207, from `correct` to `incorrect`. 1,595 images have been reviewed by a person (v1.2.0: 1,535).
- New verdict `pending`. 99 Arabic images that already have one native verdict are being read by a second native speaker (batch AR-057), after the LingT2I authors' check raised questions about some of them. Until that is submitted they are left out of the accuracy table, and the README shows how far they could move each model's score. Then the second reader's clear call decides, an unsure one makes the record `unsure`, and both calls stay in `reviews`.
- What counts as `correct` is now described the way we have been judging it: a native reader takes the image for the target word at a glance. The old wording asked every dot and mark to match, which was stricter than our verdicts. No verdict changes because of this.
- `rendered_text` holds only what the image says. Reviewers' comments moved to the new field `rendered_note`.
- 23 images that native speakers marked `incorrect` in v1.2.0 had an empty `error_types`; an AI assistant has filled them in from the images and the native reviewers' notes.
- `data/summary.json` has three more fields: `pending`, and `accuracy_low` / `accuracy_high`, the accuracy if every pending image turned out wrong / right.
- README and SCHEMA: `language` is the language of the prompt, not of the text in the image. New section on the LingT2I experiment that used this dataset. Steps to reproduce the monthly leaderboard, from this version or from v1.2.0, and how far the Arabic batches have got.
- Scripts: one function decides the verdict from native reviews, used by both `build_dataset.py` and `merge_native_review.py`, with tests in `tests/`.

## v1.2.0 (2026-12-01)

Version DOI: [10.5281/zenodo.24703433](https://doi.org/10.5281/zenodo.24703433).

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
