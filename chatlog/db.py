import os
import sqlite3
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional

# Default directory for chatlogs
DEFAULT_DATA_DIR = os.path.expanduser("~/.chatlog")
DB_PATH = os.path.join(DEFAULT_DATA_DIR, "chatlog.db")
SESSIONS_DIR = os.path.join(DEFAULT_DATA_DIR, "sessions")


def init_db() -> None:
    """Initializes the database and creates required directories."""
    # Ensure directories exist
    os.makedirs(DEFAULT_DATA_DIR, exist_ok=True)
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    
    # Connect and create tables
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create sessions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uuid TEXT UNIQUE NOT NULL,
            command TEXT NOT NULL,
            title TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT,
            duration_seconds REAL,
            status TEXT NOT NULL,
            events_path TEXT NOT NULL,
            clean_text TEXT
        )
    """)
    
    # Create index on search and start_time
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_start_time ON sessions(start_time)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_command ON sessions(command)")
    
    conn.commit()
    conn.close()


def create_session(command: str, title: Optional[str] = None) -> Dict[str, Any]:
    """Creates a new session and returns its metadata."""
    init_db()
    
    sess_uuid = str(uuid.uuid4())
    start_time = datetime.now().isoformat()
    events_path = os.path.join(SESSIONS_DIR, f"{sess_uuid}.jsonl")
    
    if not title:
        readable_date = datetime.now().strftime("%Y-%m-%d %H:%M")
        title = f"Chat with {os.path.basename(command)} ({readable_date})"
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO sessions (uuid, command, title, start_time, status, events_path, clean_text)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (sess_uuid, command, title, start_time, 'running', events_path, ""))
    
    conn.commit()
    conn.close()
    
    return {
        "uuid": sess_uuid,
        "command": command,
        "title": title,
        "start_time": start_time,
        "status": "running",
        "events_path": events_path
    }


def update_session(sess_uuid: str, status: str, clean_text: str, title: Optional[str] = None) -> None:
    """Updates a session on completion or failure."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Retrieve start time
    cursor.execute("SELECT start_time, title FROM sessions WHERE uuid = ?", (sess_uuid,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise ValueError(f"Session with UUID {sess_uuid} not found.")
        
    start_time_str, current_title = row
    start_time = datetime.fromisoformat(start_time_str)
    end_time = datetime.now()
    duration_seconds = (end_time - start_time).total_seconds()
    
    final_title = title if title else current_title
    
    cursor.execute("""
        UPDATE sessions
        SET status = ?, end_time = ?, duration_seconds = ?, clean_text = ?, title = ?
        WHERE uuid = ?
    """, (status, end_time.isoformat(), duration_seconds, clean_text, final_title, sess_uuid))
    
    conn.commit()
    conn.close()


def get_sessions(limit: int = 50, offset: int = 0, search_query: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves a list of sessions, sorted by start_time descending, with optional search filtering."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    if search_query:
        # Search command, title, or clean_text
        cursor.execute("""
            SELECT id, uuid, command, title, start_time, end_time, duration_seconds, status, events_path, length(clean_text) as clean_len
            FROM sessions
            WHERE command LIKE ? OR title LIKE ? OR clean_text LIKE ?
            ORDER BY start_time DESC
            LIMIT ? OFFSET ?
        """, (f"%{search_query}%", f"%{search_query}%", f"%{search_query}%", limit, offset))
    else:
        cursor.execute("""
            SELECT id, uuid, command, title, start_time, end_time, duration_seconds, status, events_path, length(clean_text) as clean_len
            FROM sessions
            ORDER BY start_time DESC
            LIMIT ? OFFSET ?
        """, (limit, offset))
        
    rows = cursor.fetchall()
    sessions = [dict(row) for row in rows]
    conn.close()
    return sessions


def get_session(sess_id_or_uuid: str) -> Optional[Dict[str, Any]]:
    """Retrieves a single session by integer ID or UUID string."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Check if id_or_uuid is an integer
    is_numeric = False
    try:
        int(sess_id_or_uuid)
        is_numeric = True
    except ValueError:
        pass
        
    if is_numeric:
        cursor.execute("SELECT * FROM sessions WHERE id = ?", (sess_id_or_uuid,))
    else:
        cursor.execute("SELECT * FROM sessions WHERE uuid = ?", (sess_id_or_uuid,))
        
    row = cursor.fetchone()
    session = dict(row) if row else None
    conn.close()
    return session


def delete_session(sess_id_or_uuid: str) -> bool:
    """Deletes a session and its associated event log file."""
    sess = get_session(sess_id_or_uuid)
    if not sess:
        return False
        
    # Delete the events file
    events_path = sess.get("events_path")
    if events_path and os.path.exists(events_path):
        try:
            os.remove(events_path)
        except OSError:
            pass
            
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM sessions WHERE uuid = ?", (sess["uuid"],))
    conn.commit()
    conn.close()
    return True
