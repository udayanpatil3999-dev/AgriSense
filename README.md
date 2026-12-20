# AgriSense: Automated Plant Disease Detection (Crop-Specific Framework for Cotton and Soybean)

Educational demo only. Image bytes select a synthetic example, including the automatic crop and confidence. The 16 cotton and 17 soybean categories are candidate labels. English guidance and translations require expert review. No pesticide advice, validated diagnosis, severity estimate or field performance claim.

## Windows and Python 3.10
Run run_api.bat and open http://127.0.0.1:8000 or run run_streamlit.bat separately. Use UTF-8 (set PYTHONUTF8=1). Edit frontend/diseases.json then run python scripts/sync_data.py. For static hosting set frontend/config.js to an HTTPS API origin and AGRISENSE_CORS to a comma-separated frontend origin list. Images are processed in memory or transient upload files. Browser history stores the latest 100 results. Feedback uses local SQLite and may disappear on free hosting.

## Deployment
Connect the main branch to Render using render.yaml and confirm Free in the dashboard. Keep AGRISENSE_MODE=demo. Require successful CI. Check /health, /ready and /docs, then run a sample scan. Free services sleep and filesystem storage is ephemeral. Streamlit uses streamlit/app.py from repository root. Roll back via the last successful Render deploy and revert the problematic source commit via PR. Restore demo mode before replacing a failed model release.

## Manual research only
Use a separate Python environment with pip install -r requirements-training.txt. Put licensed images in datasets/TASK/LABEL/GROUP/file.jpg. Group IDs must identify independent field or plant groups across labels. Use at least 20 groups per class. Use stable catalogue IDs, leaf/non_leaf or Cotton/Soybean/Unsupported as appropriate.

    python scripts/prepare.py datasets/cotton
    python scripts/train.py cotton --version pilot1 --dataset field1 --arch mobilenetv4_conv_small --batch 4

Inspect data/review.json and split counts before training. Resolve duplicates across groups and repeat preparation. The grouped 14/3/3 fold allocation approximates 70/15/15. Preparation replaces the manifest. Repeat both commands for soybean, leaf_gate and crop_router with matching version and architecture. Other options are tf_efficientnetv2_s and resnet50. Reduce batch size to 2 on limited VRAM. Pretrained initialization needs internet. Outputs under runs/VERSION/ARCH include state dictionaries, metrics and registry. Preserve each run under a unique version. Convert results with python scripts/benchmarks.py runs/pilot1/mobilenetv4_conv_small/cotton.json data/results.csv and reverse the arguments with benchmarks.json as destination to import reviewed records.

Store artifacts privately. Mount an immutable reviewed directory on staging and set AGRISENSE_REGISTRY to its registry.json. Verify checksums, label order, transforms, calibrated thresholds, held-out and field results, approved guidance and staging predictions before any real release. Set AGRISENSE_MODE=real explicitly only on prepared hosts with model dependencies. Restart when changing registries. Configure gradcam_layer only after checking a compatible spatial module. Never expose training as an endpoint.
