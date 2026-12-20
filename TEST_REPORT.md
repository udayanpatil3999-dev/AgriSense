# AgriSense local verification
Python 3.10.8 on Windows. Run python -m pip install pytest httpx playwright then python -m pytest -q and node --check frontend/app.js. Seven passed and optional TorchScript test skipped (torch absent). Starlette emitted a client deprecation warning.

Run tests/browser.py with Edge and local demo servers on ports 8011 and 8511 in a test environment. It submits one feedback record. Passed mobile width, nav, sample scan, language retention, download, feedback, crop/search, connection controls, history persistence and deletion, desktop and Streamlit startup. No page errors observed.

Outstanding tests include physical camera denial, full file/drop matrix, network timeout, printed PDF, populated research views, Streamlit uploads, actual model formats and public deployment. No training performed.

## Render verification
The Free service at https://agrisense-ctpo.onrender.com served the demo. Health and readiness confirmed zero models. Edge passed public sample analysis, language switching, download, history, manual reconnect, crop/search and 375px width checks on the first release. Local API coverage now includes three file types, corrupt and oversized requests, feedback validation, localized records and routing availability. 12 passed, optional TorchScript skipped.

Release dadb8cb on Render Free passed both live Edge scripts. The extended suite exercised 33 library results in each locale at 375px, broken image recovery, drag-and-drop of the licensed soybean field photograph, a labelled synthetic result, Grad-CAM absence, PDF generation and clear. Reproduce with python tests/extended_browser.py https://agrisense-ctpo.onrender.com. Physical camera behavior still needs a mobile device. GitHub Actions passed, but automatic deployment was blocked by missing GitHub App repository access and this release was deployed manually.

Render automatically deployed f6ada06 after CI. All 33 entries served translated guidance. Live report download and history passed. A 15-second browser deadline failed for a field photo during slow uploads. Direct prediction succeeded in 10.34 seconds. The scanner now sends check_quality=true with one image upload. Local tests cover both accepted and low-resolution inputs (13 passed, one optional test skipped).
