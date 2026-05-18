# Architecture

AlphaForge Autopilot is a modular event-driven monolith:

ArenaGo / data provider → Fixed 20-asset universe → Features → Opportunities → Strategy Council → Portfolio Brain → Risk Firewall → Execution → Position Management → Decision Trace → Storage/API/Dashboard.

The current scaffold implements a minimal mock vertical slice. Role teams extend their modules without breaking `schemas.py` contracts.
