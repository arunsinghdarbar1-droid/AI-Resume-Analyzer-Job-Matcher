"""Bundle the local PDF.js distribution into a single offline HTML file."""
import base64
from pathlib import Path
import sys

root = Path(sys.argv[1] if len(sys.argv)>1 else "node_modules/pdfjs-dist")
source = Path("index.html").read_text(encoding="utf-8")
for filename, marker, tag in [
    ("studio.js", '<script src="studio.js"></script>', "script"),
    ("workspace.js", '<script src="workspace.js"></script>', "script"),
    ("workspace.css", '<link rel="stylesheet" href="workspace.css">', "style"),
]:
    if source.count(marker) != 1:
        raise ValueError(f"Missing or duplicate bundle marker for {filename}")
    source = source.replace(marker, f"<{tag}>" + Path(filename).read_text(encoding="utf-8") + f"</{tag}>")
assets = [base64.b64encode((root/"legacy"/"build"/f).read_bytes()).decode()
          for f in ("pdf.min.mjs", "pdf.worker.min.mjs")]
# Keep standard-font reads entirely local, including for file:// clients.
fonts = root / "standard_fonts"
assets.append({f.name: base64.b64encode(f.read_bytes()).decode("ascii")
               for f in sorted(fonts.iterdir()) if f.suffix in {".ttf", ".pfb"}})
if len(assets[-1]) != 14 or source.count("const pdfAssets=null;") != 1:
    raise ValueError("Check pinned PDF.js fonts and bundle marker")
import json
source = source.replace("const pdfAssets=null;", "const pdfAssets="+json.dumps(assets)+";")
license_text = (root/"LICENSE").read_text(encoding="utf-8")
for notice in ("LICENSE_FOXIT", "LICENSE_LIBERATION"):
    license_text += "\n" + notice + "\n" + (fonts/notice).read_text(encoding="utf-8")
source = source.replace("</body>", "<!-- PDF.js by Mozilla and contributors\n"+license_text+"\n--></body>")
Path("RoleLens-Pro.html").write_text(source,encoding="utf-8")
