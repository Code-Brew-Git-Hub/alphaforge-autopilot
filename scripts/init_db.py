from __future__ import annotations
import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

from alphaforge.core.config import ConfigLoader, resolve_data_dir
from alphaforge.memory.storage import build_storage

if __name__ == "__main__":
    configs = ConfigLoader().load_all()
    storage = build_storage(resolve_data_dir(configs))
    print(f"Initialized database at {storage.db_path}")
