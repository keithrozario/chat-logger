# ChatLogger (`chatlog`) 🚀

A high-fidelity, zero-latency terminal session recorder designed to automatically capture, archive, search, and replay interactive CLI AI chat sessions (such as `claude` code, `agy-cli`, `gemini-cli`, `open-code`, etc.). 

It solves the problem of "missing or lost chats" by using a dedicated local database, a pseudo-terminal (PTY) capturing engine, automatic **tmux isolation**, and a beautiful glowing dark-mode web dashboard.

---

## ✨ Features

- **Perfect Terminal Interactivity:** Uses an interactive pseudo-terminal (`pty`) so autocompletes, editor keys (arrows, backspace), full-screen CLI TUIs, and rich colors work 100% natively without lag.
- **Auto-Tmux Isolation:** Automatically spawns a dedicated, named tmux session (e.g. `chatlog-claude`) whenever you run an AI tool. This guarantees session persistence and keeps your workspace cleanly organized!
- **High-Fidelity Timing Replays:** Plays back terminal sessions character-by-character exactly as they happened, both in the terminal (`--replay`) and on the web.
- **Clean Markdown Transcripts:** Strips complex ANSI escape sequences and resolves carriage returns (`\r`) to build neat, plain-text transcripts.
- **Futuristic Web Dashboard:** A sleek, high-tech dark dashboard featuring glassmorphism, responsive searching, color-parsed PTY streams, and a playback engine.

---

## 🛠️ Quick Installation

### Prerequisite
Ensure you have `uv` (recommended) or standard Python installed.

### Install globally (via `uv`)
In the `chat logger` workspace directory, run:
```bash
uv tool install .
```
This registers the `chatlog` command globally on your system.

### Install in editable mode (for development)
```bash
uv pip install -e .
```

---

## 🚀 How to Use

### 1. Execute & Log a Chat
Just prepend `chatlog run` to your normal command:
```bash
chatlog run claude
```
- If `claude` is in your automatic tmux listing, `chatlog` will instantly spin up (or attach to) a tmux session named `chatlog-claude` and execute your logged session there!
- To run *without* tmux spawning: `chatlog run --no-tmux claude`
- To *force* tmux spawning: `chatlog run --tmux some-command`

### 2. List Your Sessions
```bash
chatlog list
```
Displays a styled table listing all past sessions, titles, start times, durations, and exit statuses.

### 3. Show a Transcript
```bash
chatlog show <ID_or_UUID>
```
To play back a live terminal replay:
```bash
chatlog show <ID_or_UUID> --replay
```
To print the raw ANSI sequence:
```bash
chatlog show <ID_or_UUID> --raw
```

### 4. Search Past Chats
```bash
chatlog search "your search query"
```
Performs a fast local search across all sessions and prints highlighted snippets of matches.

### 5. Launch the Web Dashboard
```bash
chatlog server
```
Spins up a lightweight FastAPI server. Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser to experience the dashboard.

---

## ⚙️ Configuration

Your settings are located at `~/.chatlog/config.json`. It is created automatically on first run:

```json
{
    "auto_tmux": true,
    "auto_tmux_commands": [
        "claude",
        "agy",
        "agy-cli",
        "gemini-cli",
        "open-code"
    ],
    "tmux_session_prefix": "chatlog"
}
```

- `auto_tmux`: If true, matches command basenames against the list to auto-spawn tmux.
- `auto_tmux_commands`: List of commands that trigger automatic tmux sessions.
- `tmux_session_prefix`: Name prefix for spawned tmux sessions.

---

## 💡 Pro-Tip: Transparent Shell Integration

To make logging and tmux spawning completely transparent, add these aliases to your shell config (e.g., `~/.bashrc` or `~/.zshrc`):

```bash
# Auto-wrap AI tools inside chatlog
alias claude="chatlog run claude"
alias agy="chatlog run agy-cli"
alias gemini="chatlog run gemini-cli"
```

Now, simply typing `claude` or `agy` will automatically log the session, spawn the PTY, isolate it inside a dedicated tmux workspace, and catalog everything in SQLite!
