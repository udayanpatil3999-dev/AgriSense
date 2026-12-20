# AgriSense local verification
Python 3.10.8 on Windows. Run python -m pip install pytest httpx playwright then python -m pytest -q and node --check frontend/app.js. Seven passed and optional TorchScript test skipped (torch absent). Starlette emitted a client deprecation warning.

Run tests/browser.py with Edge and local demo servers on ports 8011 and 8511 in a test environment. It submits one feedback record. Passed mobile width, nav, sample scan, language retention, download, feedback, crop/search, connection controls, history persistence and deletion, desktop and Streamlit startup. No page errors observed.

Outstanding tests include physical camera denial, full file/drop matrix, network timeout, printed PDF, populated research views, Streamlit uploads, actual model formats and public deployment. No training performed.
