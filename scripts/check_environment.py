"""Run with .venv/Scripts/python.exe -I scripts/check_environment.py."""

import hashlib
import site
import subprocess
import sys
from importlib import import_module, metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".venv"
DATA = "data/raw/loan_approval_dataset.csv"
SHA256 = "4b5cd093d178378f4cfa8c107adb6e599b88be9d8a3b51f3b99c0d5914154e54"
PACKAGES = [
    "pandas",
    "numpy",
    "sqlalchemy",
    "mysql-connector-python",
    "python-dotenv",
    "matplotlib",
    "seaborn",
    "plotly",
    "scipy",
    "scikit-learn",
    "xgboost",
    "shap",
    "joblib",
    "streamlit",
    "jupyter",
    "ipykernel",
    "openpyxl",
    "pytest",
    "pytest-cov",
    "ruff",
    "pip-audit",
]
MODULES = {
    "mysql-connector-python": "mysql.connector",
    "python-dotenv": "dotenv",
    "scikit-learn": "sklearn",
    "jupyter": "jupyter_core",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    require(Path(sys.prefix) == VENV and sys.prefix != sys.base_prefix, "Wrong venv")
    require(Path(sys.executable) == VENV / "Scripts/python.exe", "Wrong executable")
    require(sys.version_info[:3] == (3, 14, 7), "Expected Python 3.14.7")
    require(not site.ENABLE_USER_SITE, "User site enabled")
    for directory in map(Path, sys.path):
        if "site-packages" in directory.parts:
            require(directory.is_relative_to(VENV), f"External packages in {directory}")
    print(sys.executable, sys.version, sys.base_prefix)
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        if line and not line.startswith("#"):
            name, version = line.split("==")
            require(metadata.version(name) == version, f"Pin mismatch for {name}")
    for name in PACKAGES:
        module = import_module(MODULES.get(name, name.replace("-", "_")))
        require(Path(module.__file__).is_relative_to(VENV), f"External import {name}")
        print(name, metadata.version(name))
    subprocess.run([sys.executable, "-I", "-m", "pip", "check"], check=True)
    subprocess.run(["mysql", "--version"], check=True)
    for path in [
        ".venv/Scripts/python.exe",
        ".env",
        DATA,
        "models/check.joblib",
        "assets/screenshots/test.png",
        "powerbi/.pbi/cache.abf",
        ".env.example",
    ]:
        result = subprocess.run(
            ["git", "check-ignore", "-q", "--", path], cwd=ROOT, check=False
        )
        require(
            result.returncode == int(path == ".env.example"), f"Git rule for {path}"
        )
    digest = hashlib.sha256((ROOT / DATA).read_bytes()).hexdigest()
    require(digest == SHA256, "Dataset checksum mismatch")
    print("Git exclusions OK. SHA-256", digest)


if __name__ == "__main__":
    main()
