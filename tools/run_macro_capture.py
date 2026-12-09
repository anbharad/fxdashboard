import os,sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fxdashboard.macro_capture_job import eligible,run
from fxdashboard.storage import Store
from fxsignal.macrodata import build

def main():
    clock=lambda:pd.Timestamp.now(tz="UTC")
    if os.environ.get("FX_MACRO_CAPTURE_ENABLED")!="true" or not eligible(clock()):
        print("Macro collection disabled or outside eligible window")
        return
    db=Store.postgres(os.environ["FX_STORAGE_DSN"],os.environ.get("FX_STORAGE_CA_CERT"))
    try:print(run(db,build,Path(__file__).resolve().parents[1]/"data",clock))
    finally:db.close()
if __name__=="__main__":
    try:main()
    except Exception as exc:
        print("Macro collection failed:",type(exc).__name__)
        raise SystemExit(1)
