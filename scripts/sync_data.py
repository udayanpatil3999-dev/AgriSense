from pathlib import Path
root=Path(__file__).resolve().parents[1]
(root/'streamlit/diseases.json').write_bytes((root/'frontend/diseases.json').read_bytes())
print('Disease library synchronized.')
