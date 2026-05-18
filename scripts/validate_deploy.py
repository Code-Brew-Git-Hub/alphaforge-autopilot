from pathlib import Path

required = ["Dockerfile", "entrypoint.sh", "configs", "run_agent.py", "alphaforge/core/schemas.py"]
missing = [item for item in required if not Path(item).exists()]
if missing:
    raise SystemExit(f"Missing required deployment files: {missing}")
print("Deployment files look OK")
