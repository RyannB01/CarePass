# CarePass AI | Follow-up experiments

The results below describe a research prototype. Dataset labels can be incomplete. None of the measurements establish clinical safety.

## 1. Reading printed tables

The OCR engine returns word positions at multiple image sizes. The parser groups words on a common baseline and uses the test name, numeric columns and units to identify cells. A row seen twice within a single pass still counts as one vote. Inconsistent readings stay blank for manual review.

|Images|Count|Previously exact|Exact value and unit now|Also exact interval|Held|Missed|Wrong|Errors|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Scans|26|0|25|25|0|1|0|0|
|Varied lighting|26|0|3|3|1|22|0|0|

The English sample was held for review. All four passes read 15.4, but only one read the unit correctly. No sex-specific interval was chosen automatically.

These are full-page haemoglobin results before manual correction. Across 52 images, 28 rows matched in full, 23 were missed and one was held for review. The 52 labelled images come from the [Xue report corpus](https://github.com/xuewenyuan/OCR-for-Medical-Laboratory-Reports). Some may show the same report. We inspected errors on this corpus during development, so this is a regression check. New English reports are needed to assess generalisation. The classroom app timeout is 65 seconds. The batch test allows 240 seconds on busy machines.

## 2. Fracture localisation

YOLO11s proposes regions. We fitted a linear predictor of box overlap and a median geometric correction from 120 annotated positive FracAtlas training images and 160 Graz wrist images. A separate 70 Graz patients selected the output count, reranking and coordinate adjustment by AP50. One image per patient was chosen by hash. The other 135 patients were reserved for this comparison. The earlier baseline evaluation included these images, so this is a new split of an existing benchmark.

Validation choice used a maximum of 1 regions per image. Learned ranking — True. Coordinate adjustment — False.

|Configuration|Proposed boxes|Matched at IoU 0.5|AP50|mAP50–95|
|---|---:|---:|---:|---:|
|Original 0.25 floor|5|1 / 110|0.0099|0.0030|
|Lower floor + count cap|134|18 / 110|0.0663|0.0180|
|Ranking and correction|134|21 / 110|0.1055|0.0203|
|Validation selection|134|20 / 110|0.0925|0.0183|

All alternatives use a proposal floor of 0.001 and a maximum of 12 candidates before reranking. AP uses 101 recall levels with one-to-one matching. Only teaching images offer the experimental overlay. The pediatric wrist test produced 134 candidate regions for 135 images. Of these, 114 failed to match at IoU 0.50. Validation selected the learned ranking without geometric correction, even though the corrected version later scored slightly higher on the test set. The adult chart keeps its original detector. Training data include [FracAtlas VLM 512](https://huggingface.co/datasets/magnooj/fracatlas-vlm-512) and [GRAZPEDWRI-DX](https://doi.org/10.1038/s41597-022-01328-z).

## 3. Atelectasis sensitivity

Validation selected the highest score threshold reaching at least 85% sensitivity on 249 positive validation images. The optional comparison uses 0.12513 on the sigmoid scale. The underlying scores are unchanged. AUROC therefore stays the same at both thresholds.

|Set|Threshold|True positives|False positives|Sensitivity|Specificity|AUROC|
|---|---|---:|---:|---:|---:|---:|
|NIH test|standard|57 / 121|329 / 1879|47.1%|82.5%|0.729|
|NIH test|sensitive|97 / 121|894 / 1879|80.2%|52.4%|0.729|
|Indiana|standard|11 / 46|44 / 554|23.9%|92.1%|0.728|
|Indiana|sensitive|24 / 46|127 / 554|52.2%|77.1%|0.728|

The extra false positives are why this setting is off by default. The earlier NIH results informed the decision to investigate sensitivity. No Indiana labels were used to choose a cutoff.

## 4. Independent hospital collection

Using the [Indiana University collection](https://pmc.ncbi.nlm.nih.gov/articles/PMC5009925/), we selected one frontal image per report by filename, excluded unindexed reports and sampled by hashed report ID. 600 distinct images were scored. The unit is a report. The mirror does not establish unique patient identities or ages. Labels use the indexed Problems field. Absence of a tag is counted as negative. No images or reports from this collection were used to fit the model.

|Report tag|Positive|Original AUROC|Adapted AUROC|95% interval for adapted AUROC|95% interval for change|
|---|---:|---:|---:|---|---|
|pulmonary atelectasis|46|0.697|0.728|0.655 to 0.794|-0.039 to +0.105|
|cardiomegaly|54|0.765|0.763|0.694 to 0.827|-0.088 to +0.073|
|consolidation|9|0.834|0.834|0.650 to 0.969|+0.000 to +0.000|
|pulmonary edema|6|0.925|0.925|0.858 to 0.977|+0.000 to +0.000|
|pleural effusion|21|0.865|0.865|0.788 to 0.933|+0.000 to +0.000|

The NIH cardiomegaly improvement did not clearly transfer to Indiana. Both adjusted findings have intervals for the change that cross zero. Intervals use 1,000 paired report bootstrap draws. Few positives lead to unstable estimates. An interval spanning zero does not establish an improvement. The frozen model uses a CheXpert backbone with NIH-trained outputs for the first two findings.

## Reproduction

Follow README.md for the base setup. Run the scripts below from the project folder with Python. Keep the evaluation/private folder local. Use a clean cache if changing the OCR logic.

    python evaluation/layout_eval.py
    python evaluation/get_graz.py
    python evaluation/proposals.py
    python evaluation/localize.py
    python evaluation/iu_data.py
    python evaluation/operating.py
    python evaluation/followup.py
