import re

# Standard regex to find ANSI escape sequences (colors, cursor movements, erase line, etc.)
ansi_escape = re.compile(r'''
    \x1B  # ESC
    (?:   # 7-bit C1 Fe Target
        [@-Z\\-_]
    |     # or [ Control Sequence Introducer
        \[
        [0-?]*  # Parameter bytes
        [ -/]*  # Intermediate bytes
        [@-~]   # Final byte
    |     # or ] Operating System Command
        \]
        .*?
        (?:\\x07|\\x1B\\\\)  # Bell or ST
    )
''', re.VERBOSE | re.DOTALL)


def strip_ansi(text: str) -> str:
    """Strips ANSI escape codes from the text."""
    if not text:
        return ""
    # Strip basic escape sequences
    cleaned = ansi_escape.sub('', text)
    # Strip raw escape/control characters that might remain
    # (e.g. raw escape characters without full sequences)
    cleaned = cleaned.replace('\x1b', '')
    return cleaned


def normalize_text(text: str) -> str:
    """
    Cleans ANSI escape codes and processes terminal controls:
    - Normalizes carriage returns (\\r) by overwriting characters.
    - Resolves backspaces (\\b) by deleting the preceding character.
    - Removes other control codes.
    Returns clean plain text.
    """
    if not text:
        return ""

    text = strip_ansi(text)
    lines = []
    
    for line in text.splitlines():
        # Handle carriage returns (overwriting the current line)
        if '\r' in line:
            parts = line.split('\r')
            final_line = ""
            for part in parts:
                # Replace/overlay the current line with the part
                final_line = part + final_line[len(part):]
            line = final_line
        
        # Handle backspaces (deleting preceding character)
        if '\b' in line:
            new_chars = []
            for char in line:
                if char == '\b':
                    if new_chars:
                        new_chars.pop()
                else:
                    new_chars.append(char)
            line = "".join(new_chars)
            
        lines.append(line)
        
    return "\n".join(lines)
