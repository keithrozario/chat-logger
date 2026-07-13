import sys
import os
import click
import time
import base64
import json
from datetime import datetime
from typing import List, Tuple

from rich.console import Console
from rich.table import Table
from rich.markdown import Markdown
from rich.text import Text
from rich.panel import Panel

from chatlog.db import get_sessions, get_session, delete_session, init_db
from chatlog.runner import run_command_logged

# Initialize rich console
console = Console()
err_console = Console(stderr=True)

@click.group()
def cli():
    """chatlog: A high-performance terminal chat session logger and manager.
    
    Log all your interactive AI chats (agy, gemini-cli, claude, open-code, etc.)
    automatically and view them cleanly in terminal or in a local web dashboard.
    """
    init_db()


@cli.command(context_settings=dict(ignore_unknown_options=True, help_option_names=[]))
@click.option("--tmux", is_flag=True, help="Force running in a new tmux session.")
@click.option("--no-tmux", is_flag=True, help="Disable automatic tmux spawning.")
@click.argument('cmd', nargs=-1, required=True)
def run(tmux: bool, no_tmux: bool, cmd: Tuple[str, ...]):
    """Execute and log an interactive terminal command.
    
    Example:
      chatlog run claude
      chatlog run agy-cli --some-arg
    """
    cmd_list = list(cmd)
    
    # Check if command exists
    import shutil
    resolved_cmd = shutil.which(cmd_list[0])
    if not resolved_cmd:
        err_console.print(f"[bold red]Error:[/] Command '{cmd_list[0]}' not found in PATH.")
        sys.exit(1)
        
    # --- Tmux Integration Check ---
    from chatlog.config import load_config
    config = load_config()
    
    should_use_tmux = False
    if tmux:
        should_use_tmux = True
    elif not no_tmux and config.get("auto_tmux", True):
        cmd_base = os.path.basename(cmd_list[0]).lower()
        if cmd_base in [c.lower() for c in config.get("auto_tmux_commands", [])]:
            should_use_tmux = True
            
    # If tmux is desired and we are NOT already inside a tmux environment
    if should_use_tmux and "TMUX" not in os.environ:
        tmux_bin = shutil.which("tmux")
        if tmux_bin:
            cmd_base = os.path.basename(cmd_list[0])
            prefix = config.get("tmux_session_prefix", "chatlog")
            session_name = f"{prefix}-{cmd_base}"
            
            # We replace current process with tmux attaching or creating a session.
            # We must pass --no-tmux inside tmux to avoid an infinite spawning recursion.
            # Using "chatlog" via sys.argv or direct python pathing
            inner_cmd = ["chatlog", "run", "--no-tmux"] + cmd_list
            
            console.print(Panel(
                f"[bold cyan]Auto-Tmux Active[/]\n\n"
                f"Command matches automatic tmux listing.\n"
                f"Spawning/attaching to tmux session: [bold magenta]'{session_name}'[/]\n"
                f"Running command: [dim]{' '.join(cmd_list)}[/]",
                border_style="magenta"
            ))
            time.sleep(0.75)
            
            # Replace current process with tmux, passing command as separate arguments to inherit path correctly
            os.execvp("tmux", ["tmux", "new-session", "-A", "-s", session_name] + inner_cmd)
        else:
            console.print("[yellow]Warning: auto-tmux is active but 'tmux' command was not found in PATH. Proceeding in current terminal.[/]")
        
    console.print(Panel(
        f"[bold green]Starting logged session...[/]\n"
        f"[dim]Command:[/] [cyan]{' '.join(cmd_list)}[/]\n"
        f"[dim]Logs are being captured in real-time.[/]",
        border_style="cyan"
    ))
    
    try:
        sess_uuid = run_command_logged(cmd_list)
        console.print(f"\n[bold green]✓[/] Session completed and logged successfully.")
        console.print(f"[dim]Session UUID:[/] [magenta]{sess_uuid}[/]")

        console.print(f"[dim]Use [bold]chatlog show {sess_uuid}[/] to view the log, or [bold]chatlog server[/] to open the dashboard.[/]\n")
    except Exception as e:
        err_console.print(f"\n[bold red]Error running logged session:[/] {e}")
        sys.exit(1)


@cli.command(name="list")
@click.option("--limit", default=20, help="Number of sessions to show.")
@click.option("--search", default=None, help="Filter sessions by search query.")
def list_sessions(limit: int, search: str):
    """List recorded chat sessions."""
    sessions = get_sessions(limit=limit, search_query=search)
    
    if not sessions:
        if search:
            console.print(f"[yellow]No sessions found matching '{search}'.[/]")
        else:
            console.print("[yellow]No recorded sessions found. Run a session using [bold]chatlog run <command>[/].[/]")
        return

    table = Table(title="Recorded Chat Sessions", border_style="dim", header_style="bold cyan")
    table.add_column("ID", justify="right", style="green")
    table.add_column("Command/Tool", style="yellow")
    table.add_column("Title/Description", style="white")
    table.add_column("Started At", style="blue")
    table.add_column("Duration", justify="right", style="magenta")
    table.add_column("Status", style="bold")

    for sess in sessions:
        # Format start time
        try:
            dt = datetime.fromisoformat(sess["start_time"])
            started_str = dt.strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            started_str = sess["start_time"]
            
        # Format duration
        dur = sess["duration_seconds"]
        if dur is not None:
            if dur < 60:
                dur_str = f"{dur:.1f}s"
            else:
                dur_str = f"{int(dur // 60)}m {int(dur % 60)}s"
        else:
            dur_str = "N/A"
            
        # Status coloring
        status = sess["status"]
        if status == "completed":
            status_str = "[green]Completed[/]"
        elif status == "running":
            status_str = "[yellow blink]Running...[/]"
        elif status == "completed_with_errors":
            status_str = "[yellow]Completed*[/]"
        else:
            status_str = f"[red]{status}[/]"
            
        table.add_row(
            str(sess["id"]),
            os.path.basename(sess["command"].split()[0]),
            sess["title"],
            started_str,
            dur_str,
            status_str
        )
        
    console.print(table)


@cli.command()
@click.argument("session_id_or_uuid")
@click.option("--replay", is_flag=True, help="Replay the session in real-time.")
@click.option("--raw", is_flag=True, help="Output the raw ANSI stream instead of clean text.")
def show(session_id_or_uuid: str, replay: bool, raw: bool):
    """View a detailed transcript of a session.
    
    Accepts local ID or global UUID.
    """
    sess = get_session(session_id_or_uuid)
    if not sess:
        err_console.print(f"[bold red]Error:[/] Session '{session_id_or_uuid}' not found.")
        sys.exit(1)
        
    events_path = sess.get("events_path")
    
    if replay:
        if not events_path or not os.path.exists(events_path):
            err_console.print("[red]Error: Event log file missing. Cannot replay.[/]")
            sys.exit(1)
            
        console.print("[bold cyan]Replaying session...[/] (Press Ctrl+C to stop)")
        try:
            with open(events_path, "r", encoding="utf-8") as f:
                last_time = None
                for line in f:
                    event = json.loads(line)
                    if event["type"] == "output":
                        curr_time = event["time"]
                        if last_time is not None:
                            delay = curr_time - last_time
                            # Cap maximum delay between characters to keep replay engaging
                            if delay > 2.0:
                                delay = 0.5
                            elif delay < 0:
                                delay = 0
                            time.sleep(delay)
                        last_time = curr_time
                        
                        data_bytes = base64.b64decode(event["data"])
                        sys.stdout.buffer.write(data_bytes)
                        sys.stdout.flush()
            console.print("\n[bold green]--- Replay Finished ---[/]")
        except KeyboardInterrupt:
            console.print("\n[yellow]--- Replay Aborted ---[/]")
        return

    if raw:
        if not events_path or not os.path.exists(events_path):
            err_console.print("[red]Error: Event log file missing. Cannot show raw stream.[/]")
            sys.exit(1)
        with open(events_path, "r", encoding="utf-8") as f:
            for line in f:
                event = json.loads(line)
                if event["type"] == "output":
                    sys.stdout.buffer.write(base64.b64decode(event["data"]))
        sys.stdout.flush()
        return

    # Default view: Display beautifully cleaned text
    console.print(Panel(
        f"[bold cyan]Session Details[/]\n"
        f"[dim]UUID:[/] {sess['uuid']}\n"
        f"[dim]Title:[/] {sess['title']}\n"
        f"[dim]Command:[/] {sess['command']}\n"
        f"[dim]Started:[/] {sess['start_time']}\n"
        f"[dim]Status:[/] {sess['status']}",
        border_style="cyan"
    ))
    
    clean_text = sess.get("clean_text")
    if clean_text:
        console.print("[bold yellow]--- Transcript ---[/]\n")
        # Try to parse Markdown from the chat log. Many chats with AI are markdown-rich!
        # If it has some backticks or headers, we render it as markdown, otherwise plain text.
        if "```" in clean_text or "\n#" in clean_text or "**" in clean_text:
            console.print(Markdown(clean_text))
        else:
            console.print(clean_text)
        console.print("\n[bold yellow]--- End of Transcript ---[/]")
    else:
        console.print("[yellow]No transcript data found for this session.[/]")


@cli.command()
@click.argument("query")
def search(query: str):
    """Search for text across all recorded chats."""
    sessions = get_sessions(limit=50, search_query=query)
    
    if not sessions:
        console.print(f"[yellow]No sessions matched your query '{query}'.[/]")
        return
        
    console.print(f"[bold green]Found {len(sessions)} matching sessions:[/]\n")
    for s in sessions:
        console.print(f"[bold cyan]Session #{s['id']}[/] - [yellow]{s['title']}[/]")
        console.print(f"  [dim]UUID:[/] {s['uuid']} | [dim]Command:[/] {s['command']}")
        
        # Pull the clean text to show a context snippet
        full_sess = get_session(s['uuid'])
        text = full_sess.get("clean_text", "") if full_sess else ""
        
        # Locate matches
        idx = text.lower().find(query.lower())
        if idx != -1:
            start = max(0, idx - 50)
            end = min(len(text), idx + len(query) + 80)
            snippet = text[start:end].replace("\n", " ")
            
            # Highlight match in snippet
            snippet_text = Text("  Snippet: ... ")
            snippet_text.append(snippet[:idx - start], style="dim")
            snippet_text.append(snippet[idx - start:idx - start + len(query)], style="bold red underline")
            snippet_text.append(snippet[idx - start + len(query):], style="dim")
            snippet_text.append(" ...")
            console.print(snippet_text)
        console.print("")


@cli.command()
@click.argument("session_id_or_uuid")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt.")
def delete(session_id_or_uuid: str, yes: bool):
    """Delete a recorded chat session."""
    sess = get_session(session_id_or_uuid)
    if not sess:
        err_console.print(f"[bold red]Error:[/] Session '{session_id_or_uuid}' not found.")
        sys.exit(1)
        
    if not yes:
        if not click.confirm(f"Are you sure you want to delete session '{sess['title']}'?"):
            console.print("[yellow]Cancelled.[/]")
            return
            
    if delete_session(sess["uuid"]):
        console.print("[green]✓[/] Session deleted successfully.")
    else:
        err_console.print("[red]Failed to delete session.[/]")


@cli.command()
@click.option("--port", default=8000, help="Port to run the dashboard server on.")
@click.option("--host", default="127.0.0.1", help="Host address to bind the server to.")
def server(port: int, host: str):
    """Start the local web-based chat transcript viewer/dashboard."""
    import uvicorn
    console.print(Panel(
        f"[bold green]Starting Chat Logger Dashboard...[/]\n\n"
        f"Point your browser to: [bold cyan]http://{host}:{port}[/]\n"
        f"Press [bold red]Ctrl+C[/] to stop the server.",
        title="Web Viewer Server",
        border_style="green"
    ))
    try:
        uvicorn.run("chatlog.server:app", host=host, port=port, log_level="warning")
    except KeyboardInterrupt:
        console.print("\n[yellow]Dashboard server stopped.[/]")


if __name__ == '__main__':
    cli()
