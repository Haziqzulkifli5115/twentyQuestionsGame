import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules, copy_metadata

ROOT = Path(SPECPATH).resolve().parent
WEB = ROOT / "frontend" / ".output" / "public"
ICON = ROOT / "installer" / "assets" / "icon.ico"

if not (WEB / "index.html").exists():
    raise SystemExit("Build the page first: cd frontend, then npm run generate")

datas = [
    (str(ROOT / "twenty" / "schema_sqlite.sql"), "twenty"),
    (str(ROOT / "twenty" / "schema.sql"), "twenty"),
    (str(ROOT / "twenty" / "static"), "twenty/static"),
    (str(WEB), "web"),
]
for package in ("langchain-core", "langchain-openai", "langgraph", "openai", "fastapi", "pydantic", "uvicorn"):
    datas += copy_metadata(package)

hiddenimports = collect_submodules("uvicorn") + [
    "langgraph.checkpoint.sqlite",
    "tiktoken_ext",
    "tiktoken_ext.openai_public",
]

excludes = [
    "psycopg",
    "psycopg_binary",
    "psycopg_pool",
    "langgraph.checkpoint.postgres",
    "pytest",
    "IPython",
    "matplotlib",
]

analysis = Analysis(
    [str(ROOT / "installer" / "launch.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="TwentyQuestions",
    console=False,
    icon=str(ICON) if sys.platform == "win32" else None,
)
COLLECT(exe, analysis.binaries, analysis.datas, name="TwentyQuestions")
