"""Build short notes from the four experiments. Run last."""
from pathlib import Path
import json
base=Path(__file__).resolve().parent
def load(name):return json.loads((base/(name+'.json')).read_text())
ocr,old,boxes,op,iu=map(load,['layout-ocr','real-ocr','wrist','sensitivity','indiana'])
out=['# CarePass AI | Follow-up experiments','',
'The results below describe a research prototype. Dataset labels can be incomplete. None of the measurements establish clinical safety.',
'','## 1. Reading printed tables','',
'The OCR engine returns word positions at multiple image sizes. The parser groups words on a common baseline and uses the test name, numeric columns and units to identify cells. A row seen twice within a single pass still counts as one vote. Inconsistent readings stay blank for manual review.',
'','|Images|Count|Previously exact|Exact value and unit now|Also exact interval|Held|Missed|Wrong|Errors|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for name in ['scan','illu']:
    d=ocr[name]
    out.append('|'+('Scans' if name=='scan' else 'Varied lighting')+'|'+str(d['images'])+'|'+str(old[name].get('exact_value_unit',0))+'|'+'|'.join(str(d.get(k,0)) for k in ('exact_value_unit','exact_with_interval','review','miss','wrong','error'))+'|')
out += ['',f"The English sample was held for review. All four passes read 15.4, but only one read the unit correctly. No sex-specific interval was chosen automatically.",
'','These are full-page haemoglobin results before manual correction. Across 52 images, 28 rows matched in full, 23 were missed and one was held for review. The 52 labelled images come from the [Xue report corpus](https://github.com/xuewenyuan/OCR-for-Medical-Laboratory-Reports). Some may show the same report. We inspected errors on this corpus during development, so this is a regression check. New English reports are needed to assess generalisation. The classroom app timeout is 65 seconds. The batch test allows 240 seconds on busy machines.',
'','## 2. Fracture localisation','',
'YOLO11s proposes regions. We fitted a linear predictor of box overlap and a median geometric correction from 120 annotated positive FracAtlas training images and 160 Graz wrist images. A separate 70 Graz patients selected the output count, reranking and coordinate adjustment by AP50. One image per patient was chosen by hash. The other 135 patients were reserved for this comparison. The earlier baseline evaluation included these images, so this is a new split of an existing benchmark.',
'',f"Validation choice used a maximum of {boxes['choice'][0]} regions per image. Learned ranking — {bool(boxes['choice'][1])}. Coordinate adjustment — {bool(boxes['choice'][2])}.",
'','|Configuration|Proposed boxes|Matched at IoU 0.5|AP50|mAP50–95|','|---|---:|---:|---:|---:|']
for k,title in [('original','Original 0.25 floor'),('lower_only','Lower floor + count cap'),('learned','Ranking and correction'),('selected','Validation selection')]:
    m=boxes[k];out.append(f"|{title}|{m['boxes']}|{m['hits']} / {m['truth']}|{m['AP50']:.4f}|{m['mAP']:.4f}|")
out+=['','All alternatives use a proposal floor of 0.001 and a maximum of 12 candidates before reranking. AP uses 101 recall levels with one-to-one matching. Only teaching images offer the experimental overlay. The pediatric wrist test produced 134 candidate regions for 135 images. Of these, 114 failed to match at IoU 0.50. Validation selected the learned ranking without geometric correction, even though the corrected version later scored slightly higher on the test set. The adult chart keeps its original detector. Training data include [FracAtlas VLM 512](https://huggingface.co/datasets/magnooj/fracatlas-vlm-512) and [GRAZPEDWRI-DX](https://doi.org/10.1038/s41597-022-01328-z).',
'','## 3. Atelectasis sensitivity','',
f"Validation selected the highest score threshold reaching at least 85% sensitivity on 249 positive validation images. The optional comparison uses {op['score']:.5f} on the sigmoid scale. The underlying scores are unchanged. AUROC therefore stays the same at both thresholds.",
'','|Set|Threshold|True positives|False positives|Sensitivity|Specificity|AUROC|','|---|---|---:|---:|---:|---:|---:|']
for name,d in [('NIH test',op['nih']),('Indiana',iu['atelectasis'])]:
    for k in ['standard','sensitive']:
        m=d[k];out.append(f"|{name}|{k}|{m['tp']} / {d['positives']}|{m['fp']} / {d['total']-d['positives']}|{m['sensitivity']:.1%}|{m['specificity']:.1%}|{d['auc']:.3f}|")
out+=['','The extra false positives are why this setting is off by default. The earlier NIH results informed the decision to investigate sensitivity. No Indiana labels were used to choose a cutoff.',
'','## 4. Independent hospital collection','',
f"Using the [Indiana University collection](https://pmc.ncbi.nlm.nih.gov/articles/PMC5009925/), we selected one frontal image per report by filename, excluded unindexed reports and sampled by hashed report ID. {iu['reports']} distinct images were scored. The unit is a report. The mirror does not establish unique patient identities or ages. Labels use the indexed Problems field. Absence of a tag is counted as negative. No images or reports from this collection were used to fit the model.",
'','|Report tag|Positive|Original AUROC|Adapted AUROC|95% interval for adapted AUROC|95% interval for change|','|---|---:|---:|---:|---|---|']
for tag,r in iu['metrics'].items():
    if not r['positive']:out.append(f"|{tag}|0|Unavailable|Unavailable|—|—|");continue
    a,b=r['interval']
    out.append(f"|{tag}|{r['positive']}|{r['before']:.3f}|{r['after']:.3f}|{a[0]:.3f} to {a[1]:.3f}|{b[0]:+.3f} to {b[1]:+.3f}|")
out+=['','The NIH cardiomegaly improvement did not clearly transfer to Indiana. Both adjusted findings have intervals for the change that cross zero. Intervals use 1,000 paired report bootstrap draws. Few positives lead to unstable estimates. An interval spanning zero does not establish an improvement. The frozen model uses a CheXpert backbone with NIH-trained outputs for the first two findings.','',
'## Reproduction','',
'Follow README.md for the base setup. Run the scripts below from the project folder with Python. Keep the evaluation/private folder local. Use a clean cache if changing the OCR logic.','',
'    python evaluation/layout_eval.py','    python evaluation/get_graz.py','    python evaluation/proposals.py','    python evaluation/localize.py','    python evaluation/iu_data.py','    python evaluation/operating.py','    python evaluation/followup.py']
(base.parent/'FOLLOWUP.md').write_text('\n'.join(out)+'\n',encoding='utf8')
