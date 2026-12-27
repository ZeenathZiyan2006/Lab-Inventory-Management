# SMVITM Authorized Laboratory PC Monitoring Agent

This lightweight Python agent reports **only** authorized device availability and optional OS login identity to the existing FastAPI backend (`/api/network/agents/heartbeat`).

## Privacy & Safety Guarantees
- **NO** keylogging, password collection, screenshots, private messages, or browser content inspection.
- Must be installed **only** with college IT / administrator authorization.
- Uses a unique per-device Bearer token issued by an Admin/Server user via `POST /api/network/agents/register`. Only the SHA-256 hash of the token is stored in the database.

## Installation & Run
1. Register the lab PC in the backend (`POST /api/network/agents/register`) and copy the one-time `device_token`.
2. On the authorized lab PC, set environment variables:
   - `SMVITM_BACKEND_URL=http://<server-ip>:8000`
   - `SMVITM_DEVICE_CODE=<ASSET_ID>`
   - `SMVITM_DEVICE_TOKEN=<ONE_TIME_TOKEN>`
   - `SMVITM_HEARTBEAT_INTERVAL=30` (optional)
   - `SMVITM_REPORT_OS_USER=false` (set `true` only if permitted by college policy)
3. Run: `python agent/lab_monitor_agent.py`

## Removal
Stop the running Python process and delete the script/service and environment variables. No kernel drivers, hidden hooks, or security modifications are made.
