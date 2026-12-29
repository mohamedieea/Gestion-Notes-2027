from pathlib import Path
f = Path(__file__).resolve().parent / "index.html"
t = f.read_bytes()
tag = b'<script src="js/scan-camera.js"></script>'
if tag in t:
    print("Déjà installé")
else:
    i = t.rfind(b"</body>")
    if i < 0: raise SystemExit("</body> introuvable")
    f.with_name("index.html.avant-scan").write_bytes(t)
    f.write_bytes(t[:i] + tag + b"\n" + t[i:])
    print("OK")
