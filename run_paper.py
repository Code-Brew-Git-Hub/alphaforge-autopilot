from __future__ import annotations

from run_agent import main

if __name__ == "__main__":
    import sys
    sys.argv = [sys.argv[0], "--mode", "paper", "--cycles", "5"]
    main()
