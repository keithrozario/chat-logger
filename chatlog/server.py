import os
import json
import base64
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from chatlog.db import get_sessions, get_session, delete_session

app = FastAPI(title="Chat Logger API", version="0.1.0")

# Store the path of the templates directory
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(CURRENT_DIR, "templates")

@app.get("/api/sessions")
def list_sessions_endpoint(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    search: Optional[str] = Query(None)
):
    """Retrieves list of chat sessions."""
    try:
        return get_sessions(limit=limit, offset=offset, search_query=search)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/sessions/{uuid}")
def get_session_endpoint(uuid: str):
    """Retrieves single chat session by UUID."""
    sess = get_session(uuid)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    return sess


@app.get("/api/sessions/{uuid}/events")
def get_session_events_endpoint(uuid: str):
    """Retrieves raw events (with decoded text) for replaying/rendering."""
    sess = get_session(uuid)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
        
    events_path = sess.get("events_path")
    if not events_path or not os.path.exists(events_path):
        raise HTTPException(status_code=404, detail="Event log file not found")
        
    events = []
    try:
        with open(events_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    event = json.loads(line)
                    # Decode base64 to string
                    raw_bytes = base64.b64decode(event["data"])
                    event["text"] = raw_bytes.decode("utf-8", errors="replace")
                    # Keep the response lean
                    del event["data"]
                    events.append(event)
                except Exception:
                    continue
        return events
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading events: {e}")


@app.delete("/api/sessions/{uuid}")
def delete_session_endpoint(uuid: str):
    """Deletes a chat session."""
    success = delete_session(uuid)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found or delete failed")
    return {"status": "success", "message": "Session deleted"}


@app.get("/", response_class=HTMLResponse)
def serve_dashboard():
    """Serves the dashboard HTML single-page app."""
    index_path = os.path.join(TEMPLATES_DIR, "index.html")
    if not os.path.exists(index_path):
        # Fallback if templates directory is missing
        return HTMLResponse(
            "<h1>Chat Logger Dashboard</h1><p>Dashboard HTML template is missing.</p>",
            status_code=500
        )
    with open(index_path, "r", encoding="utf-8") as f:
        return f.read()
