"""Bundle the local PDF.js distribution into a single offline HTML file."""
import base64
from pathlib import Path
import sys

root = Path(sys.argv[1] if len(sys.argv)>1 else "node_modules/pdfjs-dist")
source = Path("index.html").read_text(encoding="utf-8")
assets = [base64.b64encode((root/"build"/f).read_bytes()).decode()
          for f in ("pdf.min.mjs", "pdf.worker.min.mjs")]
import json
source = source.replace("const pdfAssets=null;", "const pdfAssets="+json.dumps(assets)+";")
license_text = (root/"LICENSE").read_text(encoding="utf-8")
source = source.replace("</body>", "<!-- PDF.js by Mozilla and contributors\n"+license_text+"\n--></body>")
Path("RoleLens-Pro.html").write_text(source,encoding="utf-8")
