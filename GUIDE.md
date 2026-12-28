# CarePass AI workflow and research guide

[Project overview and installation](README.md)

## Register patients and link families

Enter a new synthetic email on the sign-in screen and verify the displayed code. Only new addresses see profile setup. Each patient gets a permanent CarePass ID and QR code. The sample family still opens Ananya first.

- For a dependent without an account, open **Family > Add child or dependent** and confirm guardianship. Each dependent has separate records and separate clinic sharing.
- For two parents, the original guardian opens **Family > Invite co-guardian**, chooses a dependent and enters the other parent's registered patient email. The invited parent opens **Family > Accept guardian invitation**, then chooses the child in the profile selector. This shares the original chart, CarePass ID, QR, orders and clinic permissions. Both parents can add records and manage access. The original guardian can remove a co-guardian. The invited parent can leave. Removing a guardian does not delete records or automatically revoke clinic grants.
- For an existing patient, use **Family > Link existing account**. Enter their patient email and relationship. They sign in separately and choose **Family > Approve read access** or **Decline**. Requests appear in the app. No email is sent.
- Approved adult read-only viewers can read and download the owner's records, including later updates. They cannot add records, grant clinic access, cancel orders or see other family profiles. Either side can remove the link. Existing downloads remain outside the app.
- Use separate browser profiles to test two users. Select **Refresh requests** to see changes immediately. An open linked chart checks access every five seconds.
- The app normalizes email case and spacing, blocks duplicate pending or active links, and checks normalized names and exact birth dates only against profiles already accessible to the guardian. Review matching CarePass IDs and confirm a different child to create a separate profile. Unrelated households can register namesakes independently. Name matching cannot verify identity or prevent every duplicate. For the same child, use the co-guardian invitation instead of registering twice. Different emails are not proof of different people. No identity or guardianship checks are performed outside this synthetic demo. Staff and patient roles need separate addresses.

## Reconcile duplicate dependent profiles

1. With two separate registered guardians, use **Family > Merge existing profiles**. Select the child whose ID should remain primary. Enter the other guardian's email or scan their child's QR. Only original guardians can use this workflow. Resolve any existing co-guardian links or invitations first.
2. The other parent opens **Family** and selects the matching dependent. Both agree to share a limited preview. Check names, birth dates, blood groups, record counts and order counts against your own records. Different birth dates block approval. Matching dates do not establish identity.
3. Both parents approve the same version. Record changes require a fresh review. The two IDs open one chart. Previous clinic grants end. Original files, decisions and order IDs are retained. Conflicting blood groups display as unknown. Same-day imaging is flagged by type and date only. Hash matches are grouped in Records where applicable. No clinical conflicts are resolved automatically.
4. Either guardian can start **Reverse merge**. Normally both must approve the same proposal from separate accounts, even if there are no new records. Original records return to their source IDs. Assign each new entry and order to a child by CarePass ID, then review both lists and choose **Approve and send for review**. The other guardian opens **Family > Review proposed assignments** to approve, decline or edit the proposal. Revisions replace the previous approval. A guardian may withdraw their own approval. During disagreement the chart remains merged and both guardians retain access. The non-response exception below requires a separate hospital decision. New results travel with their orders, even for older orders. No destination is preselected. If the chart changes, refresh the review before continuing. Older merges without a primary snapshot require review of untracked primary entries too. Review edits and decisions remain with the underlying record. Clinic grants end again. Previously viewed or downloaded data cannot be recalled.

The demo uses local codes and explicit human review. It cannot validate guardianship or child identity. Do not use real medical data. Test the workflow against a temporary database using the Python tests.

## Hospital mediation for disputed assignments

After a reversal proposal, open **Family > Dispute assignments > Request hospital review**. Choose **Disagreement** or, if waiting for the other guardian, **No response**. Advisory review can begin immediately. Select a hospital and the specific disputed items, add a note and confirm sharing. Either guardian may withdraw the request.

Sign in separately with **Try a demo account > City Hospital > Hospital admin** (admin@city.example). Review the selected records and associated attachments and decisions. Recommend a CarePass ID or mark insufficient evidence for each item. Send a written rationale to both guardians. Open **Family > View recommendation** as a guardian and use the suggested assignments or edit them. A recommendation never separates profiles.

### Final decisions for non-response only

The guardian waiting for a reply can select **No response > Request a binding decision** or reopen a reviewed recommendation with **Request final review**. All assignment items are shared for this request. The demo posts a dated notice in Family for both accounts. It does not send email or prove delivery. Fourteen full days must pass. The assigned hospital admin then has seven days to review and decide. These durations are classroom design choices. The chart remains merged unless a human makes a decision. A disagreement, objection, changed proposal, changed chart, closed case or disabled reviewer prevents finalization. Older merges without a baseline require ordinary review.

After the deadline, reopen the case, select **Make a binding decision**, open each attachment and supply the identity evidence, contact attempts, item references, reasons and destinations. Confirm the decision. The app separates both charts, restores original records, assigns new items, ends grants and adds case references to both activity histories. The system validates required inputs but cannot verify the truth of typed evidence or outreach.

**Case audit log** is restricted to the assigned, enabled hospital admin. It records notices, reviewer actions, evidence, final assignments, grant removal and outcome. Export a case as JSON. SQLite triggers prevent in-app updates or deletion of log entries. This is local demo storage, not independently secured archival storage. Existing cases have no retroactive notice or authority.

Ordinary case access ends after seven days, submission, withdrawal, a superseding proposal or a relevant chart change. The original hospital registration does not grant review privileges. Demo verification is simulated. For another synthetic hospital the local operator can list hospital IDs with `python disputes.py list` and provision one independently checked reviewer with `python disputes.py enable HOSPITAL_ID EMAIL`. Use `python disputes.py disable HOSPITAL_ID EMAIL` to revoke it. Use a dedicated account. This app does not perform real credential checks.

Run `python -m unittest test_family -v` for merge, dispute and reversal tests in temporary databases.

## Register facilities and join workplaces

1. On the sign-in screen, choose **Register a hospital, clinic or lab**. Enter the facility type, name, city or branch and a unique synthetic work email. Confirm the displayed code. Registration is saved in demo.sqlite immediately.
2. Hospitals and clinics use their facility account for intake and **Manage doctors**. Invite the doctor's individual email. Use the same doctor email at every workplace. Register a lab separately with its own email for receiving orders.
3. Sign in using the invited address. Accept the invitations and select **Current workplace**. A single active workplace is selected automatically on later sign-ins. Use **Change patient or workplace** to switch from an open chart. Each facility needs its own family approval.
4. Use **Refresh memberships** for new invitations. Withdrawing an invitation or removing a doctor affects only that facility. Orders retain the issuing workplace. Natural consent expiry still permits assigned uploads within seven days. Explicit revocation cancels open orders from that workplace.

Use synthetic details only. This classroom app displays codes locally, has one intake administrator per facility and does not verify licenses, employer identity or email ownership. Sign in with separate browser profiles when demonstrating different users.



Local classroom prototype using Next.js, FastAPI and SQLite. Use fictional entries only. No patient data, medical decisions or public hosting.

## Follow-up evaluation

See FOLLOWUP.md for the latest full-page OCR, wrist localisation and independent chest results. RESULTS.md records the previous benchmark. The scan parser uses OCR word positions and repeated numeric columns alongside strict text parsing. All drafts need manual review.

Under Imaging, choose Chest and run the practice example. Select Atelectasis to inspect the optional sensitivity threshold. Under Bone, run a teaching example and use Compare experimental localisation to switch overlays. The experimental ranker is excluded from chart uploads. The app uses evaluation/sensitivity.json and evaluation/wrist.json. Include both when distributing the app.

## December classroom update

Read RESULTS.md for viva answers and the full results. Clinical review now includes Diagnostics, a queue of reports to verify and decisions to record. Activity includes access administration, access changes and record updates. These use the existing simulated sessions. Staff sign in separately with synthetic identities. The December 2026 scenario refreshes untouched synthetic examples only.

Scanned laboratory reports use multiple distinct resolutions in one Tesseract worker. At least two matching parsed readings are required. Conflicts, repeated measurements and decimal risk are withheld. The OCR text panel shows the first pass. Rows missed by every pass are possible. Always compare the draft with the image. All values require manual confirmation before entering verified trends.

## Reproduce the evaluations

Run from the project root after installation. For the old baselines, original_labs.py uses the backward-compatible single-image path of ocr.cjs.

    python evaluation/bench.py --old
    python evaluation/bench.py
    python evaluation/secondary.py --old
    python evaluation/secondary.py

Both panels contain 12 synthetic reports and 36 expected rows. First-layout exact matches rose from 16 to 29, with 7 withheld and none missed. Second-layout exact matches rose from 20 to 36. Layout two varies typeface, order, spacing and values. These small synthetic tests do not measure hospital deployment accuracy.

To repeat the external evaluation, allow about 2 GB for public NIH test data. Original radiographs, patient IDs and upstream checkpoints are excluded from this repository.

    python -m pip install duckdb==2.0.1
    python evaluation/download.py
    python evaluation/chest_eval.py

The download script checks all 12 public test shards against the pinned Hugging Face revision of arudaev/chest-xray-14-320. The evaluation checks the NIH metadata digest and the CheXpert checkpoint. It uses the NIH report-derived findings, one eligible frontal image per patient and fixed hash sampling without reference to labels. This historical baseline ran without adaptation. Results include positives and 95% percentile intervals from 1,000 patient-level bootstrap resamples per finding. The arithmetic mean of the five AUROCs is 0.702. The current app uses the adapted heads described in RESULTS.md. No hospital validation or paediatric generalisation is claimed.

### Reproduce the adapted model and additional tests

Allow 6 GB for the public research files. Use a fresh project copy. Remove stale private feature caches before changing preprocessing or the data. Run the following after installing the app, both sets of image weights, Node dependencies and DuckDB.

    python evaluation/download.py --development
    python evaluation/features.py train
    python evaluation/features.py validation
    python evaluation/fit.py
    python evaluation/features.py test
    python evaluation/compare_heads.py
    python evaluation/get_graz.py
    python evaluation/graz_eval.py
    python evaluation/real_lab.py

The fit command replaces chest_heads.npz. Keep that file next to chest.py. After refitting, refresh saved example scores with python score_examples.py and rebuild with npm run build. Restart the server. The evaluations write aggregate JSON and keep source data and cached features local.

## Shared dashboard

Sign in with the demo code and choose a profile. Ask CarePass focuses the chat input. Switching profiles or roles clears the conversation. The summary shows chart facts immediately. When configured, local Qwen selects additional verified record IDs. The fallback uses chart rules.

### Who can add records?

The Add record dropdown displays the authenticated role. Disabled entries explain which other roles exist. The server checks the session, active profile grant and allowed categories independently of submitted fields. All new entries start pending review.

| Account | Allowed submissions |
|---|---|
| Personal | Self-reported allergy or medicine, personal note, copies of lab reports and images |
| Doctor | Condition, allergy, procedure, medication and clinical note |
| Clinic | Procedure or imaging |
| Lab | Lab report |

Lab reports and images require attachments. Only the doctor can review the full chart, verify entries or sign decisions. Clinic staff have intake access. Labs receive only the assigned open orders for the scanned or typed ID, even during a visit. A personal copy is always self-reported and never fulfils a lab order.

### QR and cross-facility walkthrough

1. Select Family (mira@example.com). Select a profile and open **QR & share profile**. Save the QR image or display it to staff. The QR stores just the ID, such as CP-0001. It is a reusable identifier and should be shared privately.
2. Choose City Hospital and approve 15 minutes. You may separately approve other facilities. Each has its own expiry. Access follows the patient, with dated entries retaining the source facility.
3. In a different browser profile, sign in with doctor@city.example. Use **Scan QR**, choose a **QR image**, or type the ID. The camera runs locally and requires permission. The doctor cannot open the chart without the family's approval.
4. In Labs choose **Order lab tests**. For the sample file select Haemoglobin, HbA1c and Creatinine together and send to River Diagnostics. Each order is for one report. Individual tests and panels use the five test names supported by the lab parser.
5. Let the 15-minute visit expire naturally. Do not click End access for this test. Sign in with lab@river.example and scan or type the ID. Compare the order number, patient ID and tests with the requisition. Attach public/examples/2025-01-10.pdf and submit. The same file cannot be imported twice for one profile.
6. In the family view, refresh the profile or reopen Labs to see the report pending review. A doctor needs active access again to review and confirm the results.

Seven days is a configurable classroom default in orders.py. Each order accepts one matching report from its assigned lab. A mismatch, cancellation, expiry or replay is rejected. The application checks extracted test names, so an unreadable test can block an upload, and extra information not recognised by the parser may go undetected. The software cannot establish file authenticity or patient identity from a scan. Always check the original. Explicitly ending access cancels open orders from that facility. The family can also cancel a single open order in Labs without changing the visit.


Use separate browser profiles for simultaneous users or sign out before switching accounts. Staff never need a patient code for sign-in. The local database stores the provider directory. facilities.json supplies examples only on initial setup. The server checks permissions on each request, and the staff chart polls for revocation every five seconds.

### Deployment design

Replace public demo identities with organisation-provisioned staff sign-in and MFA. Bind each user to a facility, role and active assignment. Connect the registration number or QR scan to a confirmed visit or signed lab order. Show an identity check before the upload. Give labs scoped permission to submit a result against that order, including appropriate completion after the patient leaves. Keep broader chart reading separately authorised. Record the author, facility, encounter, time and revision history. A provider can create its own encounter documentation in its electronic health record even when the patient has not shared previous outside records. Use the applicable consent and legal workflow for exchange across organisations.

The demo uses simulated accounts with role- and facility-specific sessions. Production provisioning, order integration with hospital systems and identity verification remain future work. See [SMART scopes](https://www.hl7.org/fhir/smart-app-launch/scopes-and-launch-context.html) and [ABDM exchange guidance](https://abdm.gov.in/strapicms/uploads/HIP_HIU_Guidelines_f85df336ec.pdf).


Each synthetic profile starts with three blood panels and five radiology report PDFs. Lab overviews use the supplied intervals. Imaging overviews use recorded descriptions. The examples are fictional reports without scan pixels. X-ray tools are separate. Verified lab and imaging entries accept dated decisions during clinic access. The decision history is visible to the family. Sample decisions are labelled. Never enter real records.

## Lab viewer

Labs displays the original report pages as zoomable previews. Download original retrieves the original file. New upload times are saved in UTC and displayed in IST. Older entries use matching activity events when available. Built-in samples have no upload time.

The public examples are independent of patient charts. Both are unmodified images from Wikimedia Commons under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

- [Hematology-blood test.jpg](https://commons.wikimedia.org/wiki/File:Hematology-blood_test.jpg) by Freshman404
- [Example of a Complete Blood Count.jpg](https://commons.wikimedia.org/wiki/File:Example_of_a_Complete_Blood_Count.jpg) by Dr Graham Beards

## Imaging viewer

Imaging opens on a public teaching scan. Choose a modality to see the example and the separate patient studies below. The source upload time is the public file revision time in IST, not an acquisition date. The FracAtlas time refers to the sample repository commit. Uploaded studies carry their own record date and upload timestamp. Use PDF, JPEG or PNG. Volumetric DICOM is unsupported.

The two stored X-ray results were generated locally. Run python score_examples.py after installing the weights to reproduce scanScores.json, then rebuild the frontend. The remaining three teaching overviews are prewritten AI summaries of source descriptions. They do not run inference on pixels. All example decisions are fictional.

Additional unmodified public images from Wikimedia Commons

- [Brain CT](https://commons.wikimedia.org/wiki/File:CT_of_a_normal_brain,_axial_12.png) by Mikael Haggstrom, MD, CC0.
- [Brain MRI](https://commons.wikimedia.org/wiki/File:MRI_brain_surface_normal.jpg) by Ptrump16, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- [Gallstones](https://commons.wikimedia.org/wiki/File:Gallstones.PNG) by James Heilman, MD, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

## Run

Build the static frontend from the project root with Python 3.14 and Node 24.

    npm ci
    npm run build
    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python chest.py
    .venv\Scripts\python fracture.py
    .venv\Scripts\python serve.py

Open http://127.0.0.1:8765/ . The Windows launcher Start-CarePass.cmd uses an existing virtual environment or the current Python. Stop with Ctrl+C.

To change the UI, use Node 24, run npm ci and npm run build and refresh the browser. The API serves out/ on the same origin. Run python -m unittest -v with dependencies installed. Tests create isolated temporary databases.

## Demonstration

1. Keep mira@example.com and copy the on-screen code within two minutes. Codes work once.
2. Switch between Ananya and Mira. Ananya has two contradictory allergy entries. Open the records to see their source, date and review status.
3. Add a fictional record with a JPEG, PNG or PDF up to 5 MB. Upload the same file again to see duplicate handling.
4. Choose QR & share profile, select a facility and approve 15 minutes. The banner fills in patient details from the selected profile.
5. Ask “What is PMLE?” to see the separate NHS explanation and dated chart entry. Click the entry to highlight it. Try “Show allergies” and “Summarise records”.
6. Sign in separately as Doctor at the approved facility, enter CP-0001 and review or add a record. Verification records review of an individual entry and does not resolve a contradiction.
7. Return to family and revoke access. Open Activity to see recent actions. Sign out after the save finishes.

## Blood test walkthrough

Open Labs and download the three synthetic reports. Add each through Add record > Lab report, with the filename date and a short description. Select an English text PDF or a JPEG/PNG image. The original is kept with its source. Scans use local Tesseract.js English data installed by npm ci. No external OCR service is required. PDFs must be unlocked, 1–5 pages, up to 5 MB. Use clear, upright, single-column samples.

Approve access and open the clinician demo. In Labs, compare every result with the downloaded original, supply Demo Lab, correct any errors, and check the confirmation box. For the July sample the printed HbA1c is 5.9 % with interval 4.0–5.7. OCR can drop the decimal. Disputed rows have blank inputs. Confirm each report. Select a trend or ask Show haemoglobin. The assistant cites the record and page. Reports from different labs, units or test categories are kept separate. Series with duplicate dates are omitted.

The parser accepts Haemoglobin, HbA1c, Creatinine, Glucose and Fasting glucose in supported units with a numeric result and optional two-sided numeric interval on one line. Unrecognised rows, inequalities and split layouts may be missed. A missing interval gives no flag. No critical limits, conversions or clinical interpretations are inferred. OCR scores are page-level. Two passes may agree on an error. Inspect the original, especially decimal points and units. Sample values and reference intervals are fictional. An incorrect upload date requires a new corrected record via future amendment support. Reports without an attachment are ordinary notes.

## Chest imaging walkthrough

Run python chest.py once after installing the dependencies. It fetches the 28 MB CheXpert DenseNet-121 checkpoint from the official TorchXRayVision GitHub release and checks a pinned SHA-256. The ZIP excludes the checkpoint. Subsequent inference runs locally. The dependency list includes PyTorch, which can be a large download.

Choose Imaging and Run practice analysis. Select any of the five scores and adjust overlay opacity. The practice scan is independent of the selected profile. Source is Stillwaterising, Chest Xray PA 3-8-2010, CC0, https://commons.wikimedia.org/wiki/File:Chest_Xray_PA_3-8-2010.png . It is a teaching image, with no age inference or clinical ground truth assumed.

For a chart test, choose Mira Rao, add a de-identified adult frontal Chest X-ray as an 8-bit JPEG or PNG. Share the profile and sign in as Doctor to select that record under Imaging. Confirm projection before running. A synthetic profile must be 18 or older on the recorded scan date. This is a demo eligibility rule, not validation of the image or subject. The software cannot identify the anatomy or projection automatically. Findings are temporary and stay out of verified records. The activity log records the run.

Model mapping and architecture follow https://github.com/mlmed/torchxrayvision/blob/master/torchxrayvision/models.py (chex). After an EXIF correction and grayscale conversion the centre crop is resized to 224 square, scaled to [-1024,1024], and passed through DenseNet-121 in evaluation mode. Output indices 0,10,1,4,7 use sigmoid without operating-point remapping. Each Grad-CAM uses gradients of its logit with respect to the final rectified feature map, positive contributions only, individually normalised. Absence of an activation gives no overlay. The original preview shows the field outside the centre crop. No DICOM support, pneumonia triage, localisation ground truth or clinical performance claims. The regression test checks reproducibility, not medical accuracy.

## Bone imaging walkthrough

After installing requirements, run python fracture.py once. It downloads about 149 MB of ONNX files from a pinned revision of https://huggingface.co/MHkhan50/fracatlas-convnext-tiny and checks both SHA-256 digests. The models are excluded from the ZIP. No images leave the machine during inference.

Open Imaging, then X-ray tools, then Bone. Run each example and compare the scores and boxes with the dataset annotation. Hide boxes to inspect the preview. Practice examples are deliberately selected and cannot estimate performance. Select an eligible chart upload in the clinician view after consent. Use only de-identified classroom examples and confirm adult anatomy. The application checks the recorded age and file metadata but cannot detect wrong anatomy. It logs chart analysis without saving predictions as clinical facts.

The two pretrained networks by Muzammal Hussain use the same FracAtlas split. ConvNeXt-Tiny replaces the originally proposed EfficientNet baseline. Its greyscale image is padded to 384 square, normalised and scored using the published temperature and review rule. YOLO11s processes a 640 square image with grey padding. Detections below 0.25 are excluded and overlapping candidates above 0.70 IoU are suppressed. Normalised boxes are clipped to the unpadded image. The two scores have different meanings. A low score or absent box cannot exclude a fracture. No patient-level split or independent clinical validation is claimed.

Sample JPEGs from Abedeen et al. (2023), FracAtlas, https://doi.org/10.1038/s41597-023-02432-4 via https://huggingface.co/spaces/MHkhan50/fracture-xray-check/tree/main/samples under CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ . The examples correspond to IMG0002300, IMG0001938 and IMG0001244. Files are unchanged from that demo. The UI generates a grayscale preview and overlays model predictions.

## Previous and current X-rays

Choose Imaging, Chest or Bone, then Compare and Run positioning test. Each teaching pair uses one public image credited above with a controlled shift and exposure adjustment. It demonstrates positioning error and model sensitivity without claiming a real follow-up. Try the wipe slider, both unaligned inputs and the difference map. The cropped dark blue border in the difference view indicates no overlap.

To compare classroom uploads, use the adult profile. Supply two different dated PNG or JPEG records of the same region, side and projection, selecting Add details for future comparison when saving each. For existing files without those fields, grant clinic access and open Imaging, Compare, Patient chart. Expand Label, inspect the original, then save the missing details. These entries are user-supplied and cannot be overwritten in this demo. Confirm the same patient's positioning before comparing. Only the matching profile can be queried. Temporary access is checked before processing and before delivery. Comparisons are logged and the results themselves are temporary.

The previous preview is resized to the reference canvas (maximum 640 pixels on its longer axis). Phase correlation initialises rigid ECC alignment. Size, rotation, translation, overlap and correlation gates reject unreliable matches. The shared area is intensity matched by mean and standard deviation. The difference map displays absolute residual intensity using fixed gain. SSIM uses local Gaussian moments on the interior overlap. Before and after errors use unit-scale intensities. The separate model scores are calculated on the two original inputs, outside registration. Unsupported bone sites get only the visual comparison.

The alignment checks are engineering heuristics, not clinical validation. The software does not confirm real identity, anatomy, acquisition technique or progression. Whole-image matching can be influenced by borders and text. It does not segment organs or track lesions. No clinical outcome can be inferred from a score or a colour change. Genuine paired-study evaluation remains pending.

## Clinical assistant

Grant access and open the clinician view. Ask 'What is PMLE?' then 'When was it recorded?' Click a citation to highlight its source. Try 'Show allergies', 'When was the appendectomy?', 'Show haemoglobin trend', or 'Compare chest X-rays'. The last action opens the comparison tool for an eligible chart scan. Pick the previous scan and manually confirm the pair before comparing. The clinician Evidence tab shows temporary model scores from this session and grant.

The question box keeps eight turns in the current view. Only the last recognised topic is passed for follow-ups. Clear conversation or leave the clinician view to discard it. The server checks clinic permission before and after retrieval. This demo does not store question text in its database. The audit log records a lookup. Use synthetic information only.

The system combines topic rules, title matching, structured confirmed lab data and word overlap on the first five pages of up to twelve recent verified text PDFs outside Labs. It searches up to 12,000 characters per page. Scanned general PDFs, handwriting and arbitrary medical topics are unsupported. General information comes from the offline topic catalogue described below. The assistant shows pending chart entries separately from verified facts. Retrieval can miss relevant sources and return unrelated ones.

Optional model setup: serve.py looks for llama-server in PATH or in the Windows Ollama installation, and for the qwen2.5:3b manifest under OLLAMA_MODELS or the usual home directory. If Ollama is available, ollama pull qwen2.5:3b can provision the weights. Alternatively set CAREPASS_LLAMA_SERVER and CAREPASS_QWEN_GGUF to trusted local executable and Qwen2.5 3B Instruct GGUF paths. These files are not included. The launcher starts a CPU worker on an authenticated loopback port. It directly uses llama.cpp to avoid an Ollama runner version mismatch observed on the development machine. It does not require a hosted API.

The model selects one of up to eight short retrieved evidence snippets or abstains. A constrained decoder returns a source index. Application templates compose the response using exact stored values and citations. The assistant cannot generate arbitrary medical advice or modify records. The label Chart lookup indicates lookup without model selection. For deterministic tests or a lookup-only server, use python -m uvicorn main:app --port 8765.

## Combined clinical evidence

Open the clinician dashboard and select Evidence, or ask “What changed since the last visit?” and open the combined view. Compare the two latest verified record dates. The demo has no formal visit table. Record dates cannot establish visit boundaries or symptom onset.

Evidence combines chart entries, pending and conflicting allergies, confirmed lab results with page links, prior reports and temporary imaging outputs. Click a source to find it. The most recent measurement for each test, unit and laboratory is paired with the preceding distinct date. Same-day ambiguity blocks calculations. Changes in percentages are absolute percentage points. Ranges are copied from the originating report. Earlier values need not fall on the previous chart date.

For a complete walkthrough, choose the adult profile, approve access, confirm two sample lab reports from the same lab, and analyse a de-identified classroom upload under Imaging. Return to Clinical review and choose Evidence. Each analysis link reopens the selected input or pair for review. No model classification is promoted into a verified diagnosis. Practice runs have no effect. The current process keeps only the most recent numerical output for each record or pair per patient, session and access grant. Renewing or revoking access, sign-out or restarting clears access to those outputs. Expired results are discarded on cache maintenance. No images or overlays are added to the temporary cache.

This is a source-linked aggregation of structured observations, not a model trained to make clinical decisions across modalities. Opening the view or pressing refresh rebuilds the summary from the current chart. Already displayed pages and chat responses are snapshots.

## Ask CarePass

Both personal and doctor sessions use one field for chart questions and source-linked explanations. Try "Can you explain plueral effuson?", "What are the symptoms?", "When was her apendectomy?" and "What is dermatitis?". The matcher compares local names and aliases, handles adjacent transpositions and asks for clarification when multiple terms tie. A spelling suggestion changes the lookup only. Unknown terms can still fail, and a close spelling is never proof of a condition.

Run python evaluation/vocabulary.py to reproduce the name checks. The test wraps all 1,028 titles in simple questions, then removes a middle letter from the longest eligible word and excludes collisions with an existing name. This is a synthetic regression check, not an accuracy estimate for real user queries.

Use the same Ask CarePass field in the family or clinician view for medical definitions and patient questions. Type pneumonia and choose a suggested explanation or submit the question directly, then select Symptoms. Ask “What causes it?” to follow the same topic. Try “What is PMLE?” followed by “When was it recorded?” to compare a general explanation with a dated entry. Topic text is never written to a patient's record. An absent match does not establish absence of disease.

The bundled offline index contains 1,028 entries. It includes English health topic summary excerpts from MedlinePlus.gov, U.S. National Library of Medicine (1,016 entries from the 12 December 2026 snapshot), plus 12 supplementary entries. Source links appear in each card. The importer uses the public topic summaries only, without third-party linked articles. See https://medlineplus.gov/xml.html and https://medlineplus.gov/about/using/usingcontent/ . The supplemental sources are listed in references.py and knowledge.py.

The app searches locally by topic name, alias and selected spelling variants. Search results are limited to eight suggestions. A topic may have a separate section for symptoms or causes. Where no such section exists, the card marks the missing section and shows the overview. Excerpts are incomplete and can lose context. Consult the linked full source. Some abbreviations and multiple-topic questions may resolve incorrectly. This classroom feature provides no clinical validation, differential diagnosis, drug interaction checking or dosing guidance.

The snapshot does not update automatically. To reproduce it locally run python build_topics.py followed by the path to the archived mplus_topics_compressed_2026-12-12.zip. For a newer edition, change the URL, ZIP member and snapshot date in build_topics.py together and rerun the tests, reviewing topic counts and aliases. The application does not download the source data during a patient query. Clicking a source opens the external publisher.

## Emergency summary

Grant temporary access and choose Clinical review, then Emergency. Return to it through the tab or ask the assistant for an emergency summary. Use Refresh to rebuild from the current chart. The print button opens the system print dialog. The included Example-Emergency-Summary.pdf is an example for a fictional profile. Longer charts can span multiple pages.

The first request assembles profile demographics, allergy conflicts and missing-data prompts, verified medical history, the latest three verified imaging entries and confirmed lab measurements. Profile blood group is self-reported metadata. A record date does not establish a symptom onset or whether medication is still active. All allergy sources retain their verification labels. Draft lab results and model predictions are excluded from verified findings.

A second request lets local Qwen select up to three verified source IDs. The model can only select identifiers. Titles, dates and values are rendered from the source rows. If unavailable, a labelled deterministic selection replaces Qwen. Allergy alerts are independent of the selection. The app checks access before and after selection. Open records and lab sources by clicking the summary entries. Use Evidence for the complete record list and temporary model outputs. Printed copies cannot be revoked.

## Boundaries

All accounts are simulated. Anyone with local access can select a demo identity and read its demo code. No email is sent. Sharing survives sign-out until expiry or revocation. Copies already downloaded cannot be recalled.

SQLite stores fictional records, attachments, grants and the last activity history locally in demo.sqlite. There is no encryption, production identity verification, malware scanner, real identity check or production upload hardening. File checks cover size and signatures only. Keep the server on loopback. Never share the database. The ZIP contains no live database.

The conflict rule compares a small list of explicit no-allergy statements with other allergy entries. It cannot interpret free text reliably. Hash checks handle exact duplicate attachments per profile.
