# Wi-Fi Attendance Backend (FastAPI)

A proof-of-concept backend system that marks employee attendance automatically based on Wi-Fi network connection status.

## Features
- Records `IN` when connected to Office Wi-Fi
- Records `OUT` after disconnect > threshold (5 mins)
- Ignores short drops
- REST APIs using FastAPI

## Endpoints
- `POST /heartbeat` → Receives device heartbeat
- `GET /attendance/{user_id}` → Fetch attendance records
- `GET /health` → Health check

## Run locally
```bash
pip install -r requirements.txt
uvicorn main:app --reload
