"""Empaqueta el código del entregable de Shopify para la descarga de la página.

Solo incluye archivos que git conoce o añadiría (respeta .gitignore): sin dependencias,
sin .env y sin esta carpeta de demostración.
"""

from __future__ import annotations

import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # raíz del proyecto
OUT = ROOT / "demo-prod" / "web" / "public" / "codi-gateway-shopify.zip"


def files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "."],
        cwd=ROOT, capture_output=True, check=True,
    ).stdout.decode("utf-8")
    names = sorted(set(filter(None, out.split("\0"))))
    return [
        n for n in names
        if not n.startswith("demo-prod/")
        and n != "docs/acuerdo-privacidad.md"  # lo completa y adopta quien opera la app
        and not (Path(n).name.startswith(".env") and not n.endswith(".example"))
        and (ROOT / n).is_file()
    ]


def build() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w") as zf:
        for name in files():
            info = zipfile.ZipInfo(f"codi-gateway-shopify/{name}", date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, (ROOT / name).read_bytes().replace(b"\r\n", b"\n"))
    print(f"{OUT.name}: {len(files())} archivos")


if __name__ == "__main__":
    build()
