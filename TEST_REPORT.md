# AgriSense verification

## Public services
- https://agrisense-ctpo.onrender.com · Render Free, Python API and static site. Observed automatic deployment after CI. /health reports demo and /ready reports models_ready false.
- https://agrisense-research.streamlit.app/ · Streamlit Community Cloud, GitHub main, streamlit/app.py, Python 3.14.11 at initial deployment. Uses streamlit/requirements.txt and shared inference code.

## Executed tests
Windows Python 3.10.8, pytest with Streamlit installed, 19 passed and one optional TorchScript test skipped because torch is absent. JavaScript syntax passed. Run python -m pytest -q and node --check frontend/app.js.

Edge Playwright tests (pip install playwright with Edge installed)
- Set SITE to the Render origin and run python tests/browser.py for signed-out demo scan, navigation, JSON download, language changes, filters, manual connections and history. Without SITE this targets local servers on 8011 and 8511 and submits test feedback.
- python tests/extended_browser.py https://agrisense-ctpo.onrender.com verified 375px layout, broken image handling, field photo drag-and-drop, synthetic soybean result, PDF generation and clear. The scanner uses a single request with check_quality=true after a slow duplicate upload was observed.
- python -X utf8 tests/cloud_browser.py verified public access without owner login, field sample analysis, downloaded JSON contents, search from 33 records down to one, pending benchmarks, file upload, three languages and narrow viewport. The regression test checks report availability after each language switch.
- Locally simulated camera permission denial and verified upload fallback without capturing a photo. Tested benchmark filters and loss chart using a temporary browser fixture and timeout recovery using an intercepted network request.

## Limitations
No actual camera capture or physical phone testing. Model training, production weights, Grad-CAM accuracy, field accuracy, clinical-style severity estimates and agricultural content approval are out of scope for these demo checks. No datasets or model weights were downloaded.


Multipage revision tested locally with Edge on desktop and at 375px. Both crop profile buttons preselected the correct scanner crop. Catalogue file changes invalidate cached records.
