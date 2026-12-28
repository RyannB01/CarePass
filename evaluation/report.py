"""Write the viva notes from measured results."""
import json
from pathlib import Path
base=Path(__file__).resolve().parent
def get(key):return json.loads((base/(key+'.json')).read_text())
c,f,g,o=get('adapted'),get('fit'),get('graz'),get('real-ocr')
def ci(v):return ' to '.join(f'{k:+.3f}' for k in v)
lines=['# CarePass AI | Evaluation notes','',
'Classroom research only. These experiments compare model outputs with dataset annotations. No treatment or clinical decisions were evaluated.',
'','## Chest radiographs','',
f"Frozen CheXpert DenseNet-121 with two NIH-adapted outputs. Mean AUROC across five findings changed from {get('chest-results')['macro']:.4f} to {c['macro']:.4f}. AUROC measures ranking across thresholds. Accuracy measures how often a binary decision agrees with the label at one chosen threshold.",
'','|Finding|Positive out of 2,000|Baseline AUROC|Updated AUROC|Change, paired 95% interval|','|---|---:|---:|---:|---|']
for name,m in c['metrics'].items():
    delta=ci(m['delta_ci']) if 'delta_ci' in m else 'Unchanged'
    lines.append(f"|{name}|{m['positive']}|{m['before']:.4f}|{m['after']:.4f}|{delta}|")
lines+=['','An interval spanning zero means the direction of the change remains uncertain. Intervals use 2,000 paired patient bootstrap samples and exclude training uncertainty.','',
'|Finding and version|Accuracy|Sensitivity|Specificity|Balanced accuracy|','|---|---:|---:|---:|---:|']
for name,m in list(c['metrics'].items())[:2]:
    for key in ('original','adapted'):
        lines.append('|'+name+' '+key+'|'+ '|'.join(f'{m[key][k]:.1%}' for k in ('accuracy','sensitivity','specificity','balanced'))+'|')
lines+=['',f"Both updated outputs improved ranking and balanced accuracy, with lower sensitivity at the chosen operating points. The updated atelectasis decision missed 64 of 121 positives and the cardiomegaly decision missed 18 of 71. The app uses no binary chest decision. The selected atelectasis model uses global features and cardiomegaly uses the four spatial regions. Both are ridge fits with regularisation 0.5.\n\nOne adult frontal image per patient. The development splits contain {f['train']} training and {f['validation']} validation patients, enriched for either target. We excluded overlapping IDs before fitting. The original 2,000-patient NIH test sample was selected by ID hash without using findings. Its baseline results informed the choice of targets. This is a reused, patient-disjoint test from the adaptation dataset. A separate institution is still needed for external validation.",
'','The model compares the original output against regularised linear fits on pooled features or 2 by 2 spatial features, with fixed blends. Validation AUROC selects the blend per finding. For this table only, each version uses a validation threshold maximising sensitivity plus specificity. The app displays uncalibrated scores. Rare positives can make overall accuracy look high even with poor sensitivity. NIH labels come from report text and can contain errors. Grad-CAM uses the updated score gradients. Centre cropping can discard anatomy and high activation outside the heart cannot verify cardiomegaly.',
'','## Independent fracture stress test','',
f"From 1,202 GRAZPEDWRI-DX images, we chose one view by filename hash per patient ID. {g['evaluated']} of {g['selected']} passed preprocessing, including {g['positives']} with annotated fracture boxes. The original 16-bit PNGs were converted offline to 8-bit grayscale by dividing by 257 and rounding down. Neither resizing nor contrast fitting used labels. We checked the class indicator against the box file before inference. These are pediatric wrist radiographs from a separate dataset. The adult app restriction remains. Results do not establish performance on adult fractures or other body parts.",
'',f"ConvNeXt-Tiny at the original 0.37005 cutoff scored AUROC {g['auroc']:.3f} (95% bootstrap interval {g['ci'][0]:.3f} to {g['ci'][1]:.3f}), accuracy {g['accuracy']:.1%}, sensitivity {g['sensitivity']:.1%} and specificity {g['specificity']:.1%}. Counts before review were {g['tp']} true positives, {g['tn']} true negatives, {g['fp']} false positives and {g['fn']} false negatives. The review rule retains scores at or below 0.20 or at or above 0.80. It retained {g['retained']} cases ({g['retained']/g['evaluated']:.1%} coverage) with {g['retained_accuracy']:.1%} accuracy on that subset.",
'',f"YOLO11s produced {g['boxes']} candidate boxes for {g['annotations']} annotations. At IoU 0.50, {g['matched50']} matched one to one. AP50 was {g['ap50']:.4f} and mean AP over IoU 0.50 through 0.95 was {g['map50_95']:.4f}. These single-class, 101-point estimates use the app's score floor 0.25 and NMS IoU 0.70. The score floor limits recall, so direct comparison with unrestricted detector benchmarks is inappropriate. The detector missed most annotated boxes. Do not use absence of a box to rule out fracture. Boxes do not count injuries.",
'','## Real blood reports','',
'The de-identified Xue corpus contains Chinese tables. All 52 images with an annotated HGB row and g/L unit were included. Counts refer to images, which can show repeated reports. Each full image went through the English app before manual review. The separate crop check gives Tesseract the annotated number location, an advantage unavailable during routine upload.',
'','|Input|Images|Number in supplied crop|HGB and value on same OCR line|Exact structured value and unit|Also exact range|Missed|Held|Wrong|Errors|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for k in ['scan','illu']:
    lines.append('|'+('Scan' if k=='scan' else 'Illumination variation')+'|'+ '|'.join(str(o[k].get(a,0)) for a in ['images','oracle_crop_exact','token_on_hgb_line','exact_value_unit','exact_with_interval','miss','review','wrong','error'])+'|')
lines+=['',f"Separate English check on the bundled Freshman404 report. The first pass read Hb and 15.4 on one line — {o['english_spot_check']['token_on_hb_line']}. Exact value and unit extracted — {o['english_spot_check']['exact_value_unit']}. The two sex-specific reference ranges require review.",
'','The engine often read the digits, but the English parser could not reliably associate a test, number and unit in these layouts. No missed reading was filled manually for scoring. The next experiment should use table coordinates and a fresh test set. The full-page metric tests haemoglobin only. It cannot establish performance on other analytes or English hospital layouts. Never infer a normal result from a missing row. Confirm the original report before recording values.',
'','## Data and model credits','',
'- [NIH ChestX-ray14 resized distribution](https://huggingface.co/datasets/arudaev/chest-xray-14-320) and [TorchXRayVision](https://github.com/mlmed/torchxrayvision).',
'- [FracAtlas models by Muzammal Hussain](https://huggingface.co/MHkhan50/fracatlas-convnext-tiny).',
'- [Nagy et al., GRAZPEDWRI-DX, CC BY 4.0](https://doi.org/10.1038/s41597-022-01328-z), [image subset](https://huggingface.co/datasets/MuhammadJazib/GRAZPEDWRI-DX_SMALL) and [fracture annotations](https://huggingface.co/datasets/sahinparlak/grazpedwri-dx-fracture-labels).',
'- [Laboratory report dataset](https://github.com/xuewenyuan/OCR-for-Medical-Laboratory-Reports), [corpus description](https://doi.org/10.1186/s12911-023-02346-6) and [English example](https://commons.wikimedia.org/wiki/File:Hematology-blood_test.jpg).','',
'See README.md for commands and evaluation/ for machine-readable results.']
(base.parent/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
