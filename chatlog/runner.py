import os
import sys
import time
import json
import base64
import pathlib
import shlex
import subprocess
from typing import List

from chatlog.db import create_session, update_session
from chatlog.cleaner import normalize_text


def compile_script_session(raw_path: str, timing_path: str, events_path: str) -> str:
    """
    Parses standard Linux 'script' raw output and timing file,
    and compiles them into our unified JSONL events log.
    Returns the clean normalized text.
    """
    events = []
    output_chunks = []
    
    if not os.path.exists(raw_path):
        return ""
        
    with open(raw_path, "rb") as f:
        raw_bytes = f.read()
        
    # Find the end of the header line (usually the first line).
    # On Linux, 'script' writes a "Script started on ..." header on the first line.
    # The actual command's tracked output begins immediately after this line.
    header_end = raw_bytes.find(b"\n")
    if header_end != -1:
        byte_offset = header_end + 1
    else:
        byte_offset = 0
        
    current_time = 0.0
    
    if os.path.exists(timing_path) and os.path.getsize(timing_path) > 0:
        with open(timing_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) != 2:
                    continue
                try:
                    delay = float(parts[0])
                    num_bytes = int(parts[1])
                except ValueError:
                    continue
                    
                # Extract the chunk of bytes from raw_bytes
                chunk = raw_bytes[byte_offset:byte_offset + num_bytes]
                byte_offset += num_bytes
                
                if not chunk:
                    continue
                    
                current_time += delay
                
                # Base64 encode for JSONL
                b64_data = base64.b64encode(chunk).decode("ascii")
                event = {
                    "time": current_time,
                    "type": "output",
                    "data": b64_data
                }
                events.append(event)
                output_chunks.append(chunk)
    else:
        # Fallback if timing file is missing or empty
        # Strip header/footer lines if they exist
        chunk = raw_bytes
        chunk_str = chunk.decode("utf-8", errors="replace")
        lines = chunk_str.splitlines(keepends=True)
        filtered_lines = [l for l in lines if "Script started on" not in l and "Script done on" not in l]
        chunk = "".join(filtered_lines).encode("utf-8")
        
        b64_data = base64.b64encode(chunk).decode("ascii")
        events.append({
            "time": 0.0,
            "type": "output",
            "data": b64_data
        })
        output_chunks.append(chunk)
        
    # Write to events.jsonl
    with open(events_path, "w", encoding="utf-8") as f:
        for ev in events:
            f.write(json.dumps(ev) + "\n")
            
    # Compile clean text for search indexing
    raw_text = b"".join(output_chunks).decode("utf-8", errors="replace")
    clean_text = normalize_text(raw_text)
    
    return clean_text


def run_command_logged(cmd_args: List[str]) -> str:
    """
    Executes a terminal command logged using the native system 'script' utility.
    This architecture bypasses custom Python PTY intercept loops entirely,
    guaranteeing 100% native execution speed, terminal compatibility (resize/signals/colors),
    and zero input/echo latency.
    
    Returns the UUID of the recorded session.
    """
    if not cmd_args:
        raise ValueError("No command provided to run.")

    # Create the session record in the database
    cmd_str = " ".join(cmd_args)
    session = create_session(cmd_str)
    sess_uuid = session["uuid"]
    events_path = session["events_path"]
    
    # Deriving paths for raw output and timing logs inside the session directory
    events_path_obj = pathlib.Path(events_path)
    session_dir = events_path_obj.parent
    
    raw_path = session_dir / f"{sess_uuid}.raw"
    timing_path = session_dir / f"{sess_uuid}.timing"
    
    # Construct a shell-safe version of the command to execute under script -c
    shell_command = shlex.join(cmd_args)
    
    # Native Linux 'script' command construction
    script_cmd = [
        "script",
        "-q",
        "--flush",
        f"--timing={timing_path}",
        "-c",
        shell_command,
        str(raw_path)
    ]
    
    status = "completed"
    try:
        # Run the command with stdin/stdout/stderr fully connected to standard file descriptors
        # This keeps the session 100% interactive, responsive, and correct.
        result = subprocess.run(script_cmd)
        if result.returncode != 0:
            status = "completed_with_errors"
    except Exception as e:
        sys.stderr.write(f"\n[chatlog] Session execution error: {e}\n")
        status = "failed"
        
    # Compile the native logs to our standardized database and JSONL formats offline
    try:
        clean_text = compile_script_session(str(raw_path), str(timing_path), events_path)
        update_session(sess_uuid, status, clean_text)
    except Exception as e:
        sys.stderr.write(f"\n[chatlog] Error compiling session logs: {e}\n")
        update_session(sess_uuid, "failed", "")
        
    return sess_uuid
