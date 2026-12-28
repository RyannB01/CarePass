# CarePass AI

**A medical vision prototype for family health records, consent-based hospital intake, lab report OCR and explainable X-ray screening.**

A parent arrives at a hospital with a sick child. The clinic needs to know about allergies, recent tests and previous procedures. CarePass lets the parent share one child's existing chart for 15 minutes. The clinician can check each entry against its source while the family stays in control of access.

[![Watch the CarePass AI demo showing how a clinician explores an X-ray heatmap](docs/preview.gif)](https://github.com/RyannB01/CarePass/raw/refs/heads/main/docs/demo.mp4)

**[Watch or download the narrated demo · 2:59](https://github.com/RyannB01/CarePass/raw/refs/heads/main/docs/demo.mp4)** · [Setup](#run-locally) · [Architecture](#architecture) · [Evaluation](#evaluation) · [Detailed guide](GUIDE.md)

| Time | What to look for |
| --- | --- |
| 0:00 | Sign in with a demo code, switch profiles and check conflicting allergy reports. |
| 0:28 | Ask what PMLE means and see the source entry in the child's chart. |
| 0:40 | Identify the profile by QR, approve a hospital and open the chart as a doctor. |
| 0:54 | Spot a missing decimal in a blood report and correct the extracted value. |
| 1:26 | Explore teaching images, chest X-ray scores and the Grad-CAM overlay. |
| 2:12 | Inspect two views of a wrist and compare aligned versions of a chest X-ray. |

> **Classroom demo.** Use fictional identities and synthetic records only. Sign-in codes appear on screen. Staff verification and clinical decisions are simulated. The models have no clinical clearance in this project. Keep the server on localhost.

## How a visit works

1. **Choose a patient.** A family can create a profile, add dependents or invite a second guardian to manage the same child. Matching names and birth dates prompt review. A merge requires approval from both guardians.
2. **Grant access.** The QR code carries a CarePass ID. The guardian selects a facility and approves a 15-minute visit. Staff sign in separately. Revocation ends access early, but it cannot recall a downloaded copy.
3. **Review the evidence.** If the family reports no known allergies while a clinic records swelling after penicillin, the chart preserves both accounts. Ask CarePass separates general medical information from dated chart entries and can decline to answer when details are missing.
4. **Order and verify tests.** The doctor chooses a lab and tests. After normal visit expiry, the assigned lab can still submit one report against its open order for up to seven days from ordering. It cannot browse the chart. The doctor checks the original report before confirming values or adding a decision.
5. **Hand off the chart.** Clinical review combines an emergency summary, source links and a queue of reports awaiting review. The family can inspect the activity history and end sharing.

For facility registration, doctors working across multiple sites, duplicate profiles, record reassignment and disputed reversals, see the [workflow guide](GUIDE.md).

## Run locally

The project was developed on Windows with **Python 3.14**, **Node.js 24**, npm and Git. Run these commands in PowerShell. The first install needs internet access. No paid API key or environment file is required for the core demo.

```powershell
git clone https://github.com/RyannB01/CarePass.git
cd CarePass
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm ci
npm run build
```

For live X-ray inference, download the model checkpoints once. The project includes the small adapted chest classifier heads and sample scores. The larger checkpoints stay in the ignored `weights/` directory.

```powershell
.\.venv\Scripts\python.exe chest.py
.\.venv\Scripts\python.exe fracture.py
```

Start the app from the repository root.

```powershell
.\.venv\Scripts\python.exe serve.py
```

Open **[127.0.0.1:8765](http://127.0.0.1:8765/)**. On subsequent runs, Windows users can launch `Start-CarePass.cmd`. Stop the server with Ctrl+C. Run `npm run build` again after frontend changes. FastAPI serves the static export from `out/`.

### Try a visit in two browser profiles

| Account | Action |
| --- | --- |
| `mira@example.com` | Enter the displayed code, choose Ananya and open **QR & share profile**. Approve City Hospital. |
| `doctor@city.example` | In a separate browser profile, open `CP-0001` or scan the family QR. Open **Clinical review** or **Labs**. |
| `lab@river.example` | After the doctor sends an order to River Diagnostics, enter the same ID and attach the requested report. |

For the sample order, select Haemoglobin, HbA1c and Creatinine together. Use [the synthetic blood report](public/examples/2025-01-10.pdf). The [guide](GUIDE.md#qr-and-cross-facility-walkthrough) covers normal expiry and early cancellation.

**Optional local language model.** The app can use a local Qwen 2.5 3B model with `llama-server` to select evidence. Without the worker, chart lookup and deterministic summaries remain available. See [assistant configuration](GUIDE.md#ask-carepass).

## Architecture

```mermaid
flowchart TD
    A[Family and staff browsers] --> B[Next.js static interface]
    B --> C[FastAPI sessions and access checks]
    C --> D[Family profiles, orders and chart review]
    D <--> E[(SQLite records, attachments and audit events)]
    D --> F[Document processing]
    D --> G[Medical imaging]
    D --> H[Ask CarePass]
    F --> I[PyMuPDF and Tesseract.js]
    G --> J[PyTorch, ONNX Runtime and OpenCV]
    H --> K[Chart search and local topic index]
    K -. Optional evidence selection .-> L[Local Qwen worker]
```

| Component | Design choice |
| --- | --- |
| [API](main.py) and [records](records.py) | Server-side session and facility checks control access. SQLite keeps the synthetic demo local. |
| [Lab extraction](labs.py) and [layout analysis](layout.py) | Parse text PDFs directly. For scans, group OCR words by position and compare readings at several resolutions. Withhold uncertain values for review. |
| [Chest model](chest.py) | A CheXpert-trained DenseNet-121 scores five findings. Two outputs use NIH-adapted heads. Grad-CAM shows pixels that influenced a score. It cannot confirm disease location. |
| [Fracture screening](fracture.py) | Separate whole-image classification and candidate boxes. Two views may show the same injury. |
| [Scan comparison](comparison.py) | Align images and compare pixel differences. Positioning and exposure can change model scores without a biological change. |
| [Assistant](assistant.py) and [medical topics](knowledge.py) | Retrieve patient evidence separately from general explanations. Templates render the selected source values and dates. |

CT, MRI and ultrasound examples use published descriptions. Live image inference is limited to chest and musculoskeletal X-rays. The demo accepts PDF, JPEG and PNG uploads and does not support volumetric DICOM.

## Evaluation

| Experiment | Observed result | Interpretation |
| --- | --- | --- |
| Five chest findings on 2,000 NIH images | Mean AUROC increased from 0.7020 to 0.7716 after adaptation. | This measures ranking on the sampled test set. The cardiomegaly gain did not clearly transfer to Indiana. |
| Printed lab tables | 25 of 26 scanned targets matched exactly. Only 3 of 26 matched under varied lighting. | Image quality matters. Review the original even when extraction looks plausible. |
| Paediatric wrist localisation | The validation-selected configuration matched 20 of 110 reference boxes at IoU 0.5. | Candidate boxes miss many annotated regions. |

Read [evaluation methods and results](RESULTS.md) and [follow-up experiments](FOLLOWUP.md) for cohort definitions, uncertainty and limitations. [Reproduction steps](GUIDE.md#reproduce-the-evaluations) are separate from running the app. Research datasets and private feature caches are excluded.

## Tests and troubleshooting

Run both checkpoint download scripts before the full suite. Five inference and comparison tests require those files.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

- If the application page is missing, run `npm ci` and `npm run build` from the repository root.
- If a clinician cannot open a profile, check the selected workplace, patient ID and grant expiry. Use separate browser profiles to avoid replacing the family session.
- If an image model is unavailable, run its download script and restart the server. Check the console for download or checksum errors.

## Licence and data

Project code is covered by the [MIT licence](LICENSE). Teaching images, lab examples, medical summaries, datasets and model weights retain their respective terms. See the [image credits](GUIDE.md#imaging-viewer), [lab sources](GUIDE.md#lab-viewer) and [model notes](GUIDE.md#chest-imaging-walkthrough). The walkthrough uses synthetic profiles, cropped teaching images and AI narration.
