# CarePass AI | Evaluation notes

Classroom research only. These experiments compare model outputs with dataset annotations. No treatment or clinical decisions were evaluated.

## Chest radiographs

Frozen CheXpert DenseNet-121 with two NIH-adapted outputs. Mean AUROC across five findings changed from 0.7020 to 0.7716. AUROC measures ranking across thresholds. Accuracy measures how often a binary decision agrees with the label at one chosen threshold.

|Finding|Positive out of 2,000|Baseline AUROC|Updated AUROC|Change, paired 95% interval|
|---|---:|---:|---:|---|
|Atelectasis|121|0.6319|0.7292|+0.049 to +0.145|
|Cardiomegaly|71|0.6371|0.8877|+0.171 to +0.327|
|Consolidation|25|0.6721|0.6721|Unchanged|
|Edema|12|0.8627|0.8627|Unchanged|
|Pleural effusion|101|0.7063|0.7063|Unchanged|

An interval spanning zero means the direction of the change remains uncertain. Intervals use 2,000 paired patient bootstrap samples and exclude training uncertainty.

|Finding and version|Accuracy|Sensitivity|Specificity|Balanced accuracy|
|---|---:|---:|---:|---:|
|Atelectasis original|40.4%|72.7%|38.3%|55.5%|
|Atelectasis adapted|80.3%|47.1%|82.5%|64.8%|
|Cardiomegaly original|39.1%|84.5%|37.4%|61.0%|
|Cardiomegaly adapted|85.2%|74.6%|85.5%|80.1%|

Both updated outputs improved ranking and balanced accuracy, with lower sensitivity at the chosen operating points. The updated atelectasis decision missed 64 of 121 positives and the cardiomegaly decision missed 18 of 71. The app uses no binary chest decision. The selected atelectasis model uses global features and cardiomegaly uses the four spatial regions. Both are ridge fits with regularisation 0.5.

One adult frontal image per patient. The development splits contain 2059 training and 800 validation patients, enriched for either target. We excluded overlapping IDs before fitting. The original 2,000-patient NIH test sample was selected by ID hash without using findings. Its baseline results informed the choice of targets. This is a reused, patient-disjoint test from the adaptation dataset. A separate institution is still needed for external validation.

The model compares the original output against regularised linear fits on pooled features or 2 by 2 spatial features, with fixed blends. Validation AUROC selects the blend per finding. For this table only, each version uses a validation threshold maximising sensitivity plus specificity. The app displays uncalibrated scores. Rare positives can make overall accuracy look high even with poor sensitivity. NIH labels come from report text and can contain errors. Grad-CAM uses the updated score gradients. Centre cropping can discard anatomy and high activation outside the heart cannot verify cardiomegaly.

## Independent fracture stress test

From 1,202 GRAZPEDWRI-DX images, we chose one view by filename hash per patient ID. 365 of 365 passed preprocessing, including 184 with annotated fracture boxes. The original 16-bit PNGs were converted offline to 8-bit grayscale by dividing by 257 and rounding down. Neither resizing nor contrast fitting used labels. We checked the class indicator against the box file before inference. These are pediatric wrist radiographs from a separate dataset. The adult app restriction remains. Results do not establish performance on adult fractures or other body parts.

ConvNeXt-Tiny at the original 0.37005 cutoff scored AUROC 0.774 (95% bootstrap interval 0.726 to 0.821), accuracy 68.2%, sensitivity 75.5% and specificity 60.8%. Counts before review were 139 true positives, 110 true negatives, 71 false positives and 45 false negatives. The review rule retains scores at or below 0.20 or at or above 0.80. It retained 241 cases (66.0% coverage) with 76.8% accuracy on that subset.

YOLO11s produced 15 candidate boxes for 246 annotations. At IoU 0.50, 7 matched one to one. AP50 was 0.0272 and mean AP over IoU 0.50 through 0.95 was 0.0094. These single-class, 101-point estimates use the app's score floor 0.25 and NMS IoU 0.70. The score floor limits recall, so direct comparison with unrestricted detector benchmarks is inappropriate. The detector missed most annotated boxes. Do not use absence of a box to rule out fracture. Boxes do not count injuries.

## Real blood reports

The de-identified Xue corpus contains Chinese tables. All 52 images with an annotated HGB row and g/L unit were included. Counts refer to images, which can show repeated reports. Each full image went through the English app before manual review. The separate crop check gives Tesseract the annotated number location, an advantage unavailable during routine upload.

|Input|Images|Number in supplied crop|HGB and value on same OCR line|Exact structured value and unit|Also exact range|Missed|Held|Wrong|Errors|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Scan|26|26|23|0|0|26|0|0|0|
|Illumination variation|26|25|9|0|0|26|0|0|0|

Separate English check on the bundled Freshman404 report. The first pass read Hb and 15.4 on one line — True. Exact value and unit extracted — False. The two sex-specific reference ranges require review.

The engine often read the digits, but the English parser could not reliably associate a test, number and unit in these layouts. No missed reading was filled manually for scoring. The next experiment should use table coordinates and a fresh test set. The full-page metric tests haemoglobin only. It cannot establish performance on other analytes or English hospital layouts. Never infer a normal result from a missing row. Confirm the original report before recording values.

## Data and model credits

- [NIH ChestX-ray14 resized distribution](https://huggingface.co/datasets/arudaev/chest-xray-14-320) and [TorchXRayVision](https://github.com/mlmed/torchxrayvision).
- [FracAtlas models by Muzammal Hussain](https://huggingface.co/MHkhan50/fracatlas-convnext-tiny).
- [Nagy et al., GRAZPEDWRI-DX, CC BY 4.0](https://doi.org/10.1038/s41597-022-01328-z), [image subset](https://huggingface.co/datasets/MuhammadJazib/GRAZPEDWRI-DX_SMALL) and [fracture annotations](https://huggingface.co/datasets/sahinparlak/grazpedwri-dx-fracture-labels).
- [Laboratory report dataset](https://github.com/xuewenyuan/OCR-for-Medical-Laboratory-Reports), [corpus description](https://doi.org/10.1186/s12911-023-02346-6) and [English example](https://commons.wikimedia.org/wiki/File:Hematology-blood_test.jpg).

See README.md for commands and evaluation/ for machine-readable results.
