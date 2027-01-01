# Text in AI images: did the model spell it right?

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23815210.svg)](https://doi.org/10.5281/zenodo.23815210)

Every image we generate for **[aifont.ai](https://aifont.ai)** is checked letter by letter against the word the prompt asked for. This repo is that ledger: one record per image, with the prompt, the model, the word it was meant to write, and whether it wrote it.

<!-- stats -->
```
14,417   images
13,944   with a text verdict (AI reviewer or person)
   453   lettering styles
     8   languages
     6   image models
 1,595   also reviewed by a person
    40   disputed, waiting for a native speaker
    99   pending, waiting for a second native speaker
```

Correct / judged. First attempts with the current prompt of each published style, so every model got the same prompts:

| Language | GPT Image | Nano Banana | Grok Imagine | Seedream | Qwen-Image |
|---|---:|---:|---:|---:|---:|
| English | 406/411 | 405/407 | 404/408 | 379/400 | 377/406 |
| German | 380/383 | 382/386 | 376/383 | 340/375 | 346/380 |
| Spanish | 406/407 | 405/409 | 397/407 | 369/400 | 356/404 |
| Portuguese | 385/387 | 383/386 | 376/385 | 357/379 | 336/385 |
| Chinese (Simplified) | 266/269 | 268/270 | 258/269 | 249/266 | 242/267 |
| Japanese | 269/270 | 263/270 | 249/269 | 233/268 | 168/269 |
| Arabic | 220/238 | 246/252 | 189/232 | 126/213 | 68/216 |

99 images are `pending`: a second native Arabic speaker is reading them, and they are left out above until then. What that could change, over every image with Arabic text, whatever language its prompt is in:

| Model | Pending in the count | Correct / judged without them | If all pending are wrong – all right |
|---|---:|---:|---:|
| GPT Image | 7 | 245/266 (92.1%) | 89.7% – 92.3% |
| Nano Banana | 1 | 268/280 (95.7%) | 95.4% – 95.7% |
| Grok Imagine | 14 | 196/255 (76.9%) | 72.9% – 78.1% |
| Seedream | 33 | 127/236 (53.8%) | 47.2% – 59.5% |
| Qwen-Image | 44 | 64/236 (27.1%) | 22.9% – 38.6% |
<!-- /stats -->

### AI shouldn't get your language wrong

AI has only truly practised a handful of scripts. In the others, the result often looks convincing at a glance, until you find missing strokes and letters joined the wrong way. Model makers rarely catch these mistakes themselves; native speakers spot them instantly. Every judgement you make goes into this dataset under the name you choose.

**Want to join in your language? Write to hello@aifont.ai.** See [Native review](#native-review).

## What a record looks like

```json
{
  "id": 2172,
  "style": "witch-font",
  "language": "en",
  "target_text": "Potion",
  "model": "Qwen-Image",
  "model_id": "qwen-image-3.0-pro",
  "generated_at": "2026-10-28T17:05:33Z",
  "attempt": "first",
  "image_url": "https://cos.aifont.ai/research/attempts/witch-font/witch-font-en-qwen3pro-s1-92438.jpg",
  "gallery_id": 92438,
  "text_verdict": "correct",
  "error_types": [],
  "rendered_text": null,
  "rendered_note": null,
  "reviews": [
    { "reviewer": "ai", "text_verdict": "correct", "native_speaker": false, "zoomed": false },
    { "reviewer": "maintainer", "text_verdict": "correct", "native_speaker": false, "zoomed": true }
  ],
  "human_reviewed": true,
  "disputed": false
}
```

Field by field in [SCHEMA.md](SCHEMA.md). The prompt text is in `data/prompts.jsonl`, keyed by `prompt_hash`.

## How the images were made

- Each lettering style has one prompt per language, written in that language, with a word in that language. The same prompt goes unchanged to every model.
- Five models, called through the same service, at one fixed resolution and quality per model. A sixth, Seedream 5.5, appears only in a 60-image control test (`"purpose": "control"`) and is not in the accuracy table. `model_id` is the upstream model version at the moment of generation, read from the service's configuration, so a silent model swap shows up as a new id.
- Nothing is edited, retouched or cherry-picked. Failed images stay in the ledger. When an image was wrong we usually generated it once more; that second image is marked `"attempt": "retry"`.

## How the text was judged

- `correct` means a native reader would take the image for `target_text` at a glance. Added vowel marks, decoration (a ♡ after the word) and unusual letter shapes do not make it wrong, and neither does a missing dot or stroke if the word still reads as itself at once. To be `incorrect`, it has to read as something else: a letter added, missing, swapped or out of order, or extra words as noticeable as the target. Traditional characters in a Chinese word are fine. Upper or lower case alone does not make it wrong unless the prompt asked for one.
- `incorrect` records what kind of mistake it was (`error_types`) and, for spelling mistakes, what the image actually says (`rendered_text`). Comments the reviewer added are in `rendered_note`, mostly in Chinese.
- Every image was first judged by an AI assistant. A person then went through the ones most likely to be misjudged: every image the AI marked wrong or unsure, every Arabic image, CJK images the AI had only seen on a contact sheet, plus a random sample of the rest. The sample of 50 matched the AI on all 50, so the other AI-only verdicts are kept, with `human_reviewed: false`.
- That person was not a native speaker of most of these languages. Native Arabic speakers have reviewed the Arabic images in batch AR-001 and in 26 of the 52 batches added in 2026-11 (see Native review). Where a native speaker is sure, their call decides `text_verdict`. Images that are still disputed are `unsure` with `disputed: true` and left out of the accuracy table.
- 99 Arabic images from v1.2.0 get a second native reader (batch AR-057), because an outside check (see [Used in research](#used-in-research)) raised questions about some of them. Until that reader submits they are `pending` and left out of the accuracy table. After that the second reader's clear call decides, and if the second reader can't tell, the verdict is `unsure`. Both calls stay in `reviews`.
- `reviews` lists each reviewer's own call, so you can weigh them yourself. This is not a 100% verified ground truth, and it isn't presented as one.

## Help fix it

If you read one of these languages and an image is judged wrong, open an issue with the record `id` and what the image actually says ("Wrong verdict" template). Native speakers are what this dataset needs most, Arabic first. Accepted corrections are added as a new review under your GitHub handle, and the next release recomputes the verdict.

## Native review

AI now writes for the whole world: posters, signs, greeting cards, slides and much more. Yet it has only truly practised a handful of scripts. Switch to any other and the result often looks convincing at a glance, until you look closer and find missing strokes and letters joined the wrong way. Hundreds of millions of people speak these languages, and AI has never taken them seriously.

Model makers rarely catch these mistakes themselves; native speakers spot them instantly. So we are putting them on the table. We test one script at a time and publish every image and every judgement, with evidence clear enough that the people who build these models can see the errors, can't ignore them, and can fix them. We are starting with seven languages and will keep adding more.

This needs the eyes of native speakers. Every judgement you make speaks for everyone who shares your language: it goes into the open dataset under the name you choose to leave, so that next time AI gets your language right.

### How to take part

Every batch is listed at [aifont.ai/native-review](https://aifont.ai/native-review) in the open, for anyone to see. Invited reviewers can take any batch in their own language, and each batch is reviewed by several people separately so the answers can be checked against each other. Each answer is saved as a draft automatically, and nothing counts until you sign and submit.

Reviewing is by invitation. **Want to join in your language? Write to hello@aifont.ai.**

Each batch covers one language. For every image you see the word the model was asked to write, but not the model name or our earlier verdict, so your call is independent. Submitted results are added to this dataset as new reviews under the credit you choose; where the reviewer is sure, their call decides the verdict, and the accuracy table is recomputed. Batches:

| Batch | Language | Images | What it covers | Results |
|---|---|---|---|---|
| [AR-001](https://aifont.ai/native-review/AR-001) | Arabic | 291 | Every Arabic first attempt behind the accuracy table (v1.0.0) | [Reviewed](audits/AR-001/results.csv) by a native Arabic speaker, merged |
| [JA-001](https://aifont.ai/native-review/JA-001) | Japanese | 295 | Every Japanese first attempt behind the accuracy table (v1.0.0) | Open |
| AR-002 – AR-053 | Arabic | 1,557 | 2026-11 update: every new Arabic image in the accuracy table, then the other new ones | 26 batches reviewed and merged in v1.2.0, 2 more in v1.3.0 (results in `audits/<batch>/results.csv`); the rest open |
| AR-057 | Arabic | 99 | A second native reading of images already reviewed in AR-001, 002, 005 and 007 – 010 | By invitation; results decide the verdict of these images |
| JA-002 – JA-010 | Japanese | 252 | 2026-11 update: images the AI judged wrong or unsure, never checked zoomed in, plus a random spot check | Open |
| ZH-001 – ZH-006 | Chinese | 152 | Same as above, Chinese | Open |
| EN-001 – EN-002, ES-001 – ES-002, PT-001 – PT-002, DE-001 – DE-002 | English, Spanish, Portuguese, German | 191 | 2026-11 update: images the AI judged wrong or unsure, plus a random spot check | Open |

The 2026-11 batches are small on purpose: about 30 images each, roughly 10 minutes. Invited reviewers can take any open batch in their language at [aifont.ai/native-review](https://aifont.ai/native-review); the earlier batches in each language hold the images behind the accuracy table.

How far the Arabic batches have got in v1.3.0: 29 of AR-001 – AR-053 are submitted, 1,131 images, all first attempts; 1,130 of them count on the [monthly leaderboard](#monthly-leaderboard), which has 1,479 Arabic images. The 24 open batches hold 717 images, and 365 of those are retries or extra samples that the leaderboard doesn't count. That is why progress in batches and progress in images differ. AR-002 – AR-011 hold images the AI reviewer had called wrong, so those were read first: 462 of the 485 leaderboard images it called wrong have a native verdict, and 668 of the 893 it called right.

The image list of each batch is in [`audits/<batch>/items.csv`](audits/), submitted results in `audits/<batch>/results.csv`.

### Certificate of contribution

Every batch you submit earns a certificate of contribution. It shows your name, the language, how many images you reviewed and this dataset's DOI. Each certificate has its own public verification link, so you can put it on your CV or show it to your university or employer, and anyone can check that it is real. You can change the name on it yourself. [See a sample](https://aifont.ai/native-review/certificate/NR-SAMPLE).

![Sample certificate of contribution](assets/certificate-sample.jpg)

## Counting accuracy

Use first attempts only (`"attempt": "first"`). Retries exist because the first try failed, and extra samples were drawn after a correct one, so both lean toward correct. To compare models, also keep to the published styles (`"purpose": "published"`) and the prompt version each style uses now: new styles were drafted on one model before all five ran. `data/summary.json` and the table above are filtered that way, and leave out disputed and pending images. Most verdicts so far come from an AI reviewer (see `reviews` in each record); the batches under Native review are where people check them. Report counts, not percentages.

## Working with the text fields

- **`language` is the language of the prompt, not of the text in the image.** Arabic calligraphy styles write Arabic words from English, German or Japanese prompts too. To get every image with Arabic text, check that `target_text` is in Arabic script; filtering on `language == "ar"` misses the others.
- Use `text_verdict` as the label. `rendered_text` is what a reviewer read, not a careful transcript: it can be approximate, and it is `null` when the image is unreadable or was only described in words (`rendered_note`).

## Used in research

[LingT2I](https://github.com/RISys-Lab/LingT2I) is a benchmark for multilingual text-to-image generation. In December 2026 its authors checked the OCR step of their text rendering evaluation against v1.2.0 of this dataset, on images a person had judged ([full results](https://github.com/RISys-Lab/LingT2I/issues/1#issuecomment-8016400342)). The reader was Claude Opus 5.6.

| Text in the image | Images | OCR agrees with our verdict | Incorrect images OCR flagged | Correct images OCR flagged |
|---|---:|---:|---:|---:|
| Arabic, judged by native speakers | 1,042 | 909 (87.2%, kappa 0.72) | 297 of 357 | 73 of 685 |
| Japanese, judged by us, not native speakers | 138 | 122 (88.4%, kappa 0.74) | 39 of 49 | 6 of 89 |

For Arabic, OCR ranked the five models in the same order as the native speakers did, with rates at most 2.75 points apart. Dots and diacritics were its weak spot: it caught 66 of 93 such errors. With an open-weight reader, Qwen4-35B-A3B, agreement on Arabic fell to 63.9%. Our own AI reviewer is also a Claude model, so its agreement with this reader is not independent evidence.

Their check also pointed us to the images now in batch AR-057, so some of the verdicts behind these figures may change.

> Sicheng Zhang, Zhonghao Yan, Binzhu Xie, Shi Qiu, Muzammal Naseer, Naveed Akhtar, Mubarak Shah. *On the Limitations of Cross-Lingual Consistency in Multilingual Text-to-image Generation.* Proceedings of the 34th ACM International Conference on Multimedia, 2026, pp. 14751–14760. [doi:10.1145/3767308.3835058](https://doi.org/10.1145/3767308.3835058) · [arXiv:2608.11002](https://arxiv.org/abs/2608.11002)

## Monthly leaderboard

Each month the accuracy numbers are published as the [AI Text Rendering Leaderboard](https://aifont.ai/blog/ai-text-rendering-leaderboard), computed from the dataset version released the same day. It groups images by the script of the word instead of the prompt language, and leaves out styles that are no longer live on aifont.ai, so a count can differ by an image or two from the tables above. The changes in each version are in [CHANGELOG.md](CHANGELOG.md).

To get the leaderboard's numbers from `data/generations.jsonl`:

1. Keep `purpose == "published"`, `attempt == "first"` and the five models in the accuracy table.
2. For each `style` and `language`, keep only the `prompt_hash` of the published record with the highest `id` (the current prompt).
3. Drop the styles that are offline: `cybercab-scrawl`, `pacman-font` and `world-of-warcraft-font`.
4. Count `correct` / (`correct` + `incorrect`). Group by the script of `target_text`; for the Past months table, by the month of `generated_at` (UTC).

To get the October and November 2026 rows from v1.2.0 instead, do the same with its files and also drop the 99 `record_id`s in `audits/AR-057/items.csv` (added in v1.3.0). Everything matches except Nano Banana in November, 1,773 of 1,795 instead of 1,772, because record 10207 has been `incorrect` since v1.3.0.

## Files

| File | |
|---|---|
| `data/generations.jsonl` | One record per image |
| `data/generations.csv` | Same, flattened, without prompts |
| `data/prompts.jsonl` | Prompt text by hash |
| `data/summary.json` | Correct / incorrect by model × language, first attempts |
| `audits/<batch>/items.csv` | Images in each native review batch |
| `audits/<batch>/results.csv` | Submitted native review results |

Images are linked, not included. `gallery_id` is the image's public page on FontVibe, the service that generated it.

## License

Data: [CC BY 4.0](LICENSE). Credit "AIFont (aifont.ai)". Code in `scripts/`: MIT. See [NOTICE](NOTICE).

## Citing

DOI: [10.5281/zenodo.23815210](https://doi.org/10.5281/zenodo.23815210) (all versions). See [CITATION.cff](CITATION.cff), or GitHub's "Cite this repository" button.
