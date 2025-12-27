"""
ASCII Art Enhancement Module for Agentic-Py Backend
Integrates beautiful terminal output inspired by ~/.scripts/ascii_lib.sh
"""

import os
import sys
import time
from typing import Optional, List, Union
from datetime import datetime

# ============================================================================
# COLORS & STYLES (ANSI Codes)
# ============================================================================
class Colors:
    """ANSI color codes for beautiful terminal output"""
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    BLUE = '\033[0;34m'
    CYAN = '\033[0;36m'
    MAGENTA = '\033[0;35m'
    WHITE = '\033[1;37m'
    GRAY = '\033[0;37m'
    BRIGHT_RED = '\033[1;31m'
    BRIGHT_GREEN = '\033[1;32m'
    BRIGHT_YELLOW = '\033[1;33m'
    BRIGHT_BLUE = '\033[1;34m'
    BRIGHT_CYAN = '\033[1;36m'
    BRIGHT_WHITE = '\033[1;37m'
    NC = '\033[0m'  # No color (reset)
    
    # Background colors
    BG_RED = '\033[41m'
    BG_GREEN = '\033[42m'
    BG_YELLOW = '\033[43m'
    BG_BLUE = '\033[44m'
    BG_CYAN = '\033[46m'
    
    # Text styles
    BOLD = '\033[1m'
    DIM = '\033[2m'
    UNDERLINE = '\033[4m'
    BLINK = '\033[5m'

# ============================================================================
# BOX DRAWING CHARACTERS
# ============================================================================
class BoxChars:
    """Unicode box drawing characters"""
    # Double line box
    TL = "╔"  # Top left
    TR = "╗"  # Top right
    BL = "╚"  # Bottom left
    BR = "╝"  # Bottom right
    H = "═"   # Horizontal
    V = "║"   # Vertical
    
    # Single line box
    STL = "┌"  # Single top left
    STR = "┐"  # Single top right
    SBL = "└"  # Single bottom left
    SBR = "┘"  # Single bottom right
    SH = "─"   # Single horizontal
    SV = "│"   # Single vertical
    
    # Misc
    LINE = "─"    # Line divider
    BULLET = "•"
    ARROW = "→"
    STAR = "★"

# ============================================================================
# EMOJI & ICONS
# ============================================================================
class Icons:
    """Various icons and emoji for status messages"""
    
    # Status icons
    SUCCESS = "✓"
    ERROR = "✗"
    WARNING = "⚠"
    INFO = "ℹ"
    STATUS = "▶"
    PROCESSING = "⚙"
    
    # Random success icons
    SUCCESS_RANDOM = ["✓", "✔", "✅", "🎉", "🎊", "⭐", "💎", "🏆", "🌟", "⚡"]
    ERROR_RANDOM = ["✗", "✘", "❌", "🚫", "💀", "💥", "🔥"]
    WARNING_RANDOM = ["⚠", "⚡", "💥", "🔥", "🚨", "⚠️"]
    INFO_RANDOM = ["ℹ", "💡", "📝", "📊", "🔍", "📈"]
    
    # Activity icons
    TASK = "📋"
    MEMORY = "🧠"
    SEARCH = "🔍"
    API = "🌐"
    LLM = "🤖"
    DATABASE = "💾"
    NOTIFICATION = "📢"
    
    # Special
    LOGO = "🚀"
    CYBERSEC = "🔒"
    AGENT = "🤖"
    LAB = "🧪"
    VECTOR = "🎯"

# ============================================================================
# CORE ASCII ART FUNCTIONS
# ============================================================================
def strip_ansi(text: str) -> str:
    """Remove ANSI escape codes from text for length calculation"""
    import re
    ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
    return ansi_escape.sub('', text)

def print_box(message: str, color: str = Colors.CYAN, padding: int = 2, double_line: bool = True) -> None:
    """Print message in a beautiful bordered box"""
    
    lines = message.split('\n')
    
    # Find max line length (excluding ANSI codes)
    max_len = max(len(strip_ansi(line)) for line in lines)
    
    # Choose box characters
    if double_line:
        tl, tr, bl, br, h, v = BoxChars.TL, BoxChars.TR, BoxChars.BL, BoxChars.BR, BoxChars.H, BoxChars.V
    else:
        tl, tr, bl, br, h, v = BoxChars.STL, BoxChars.STR, BoxChars.SBL, BoxChars.SBR, BoxChars.SH, BoxChars.SV
    
    # Create border
    border = h * (max_len + padding * 2)
    
    # Print box
    print(f"{color}{tl}{border}{tr}{Colors.NC}")
    
    for line in lines:
        clean_len = len(strip_ansi(line))
        pad_right = max_len - clean_len
        padding_str = " " * padding
        right_padding_str = " " * (pad_right + padding)
        print(f"{color}{v}{Colors.NC}{padding_str}{line}{right_padding_str}{color}{v}{Colors.NC}")
    
    print(f"{color}{bl}{border}{br}{Colors.NC}")

def print_header(title: str, subtitle: str = "", width: int = 70) -> None:
    """Print a beautiful header with title and optional subtitle"""
    print()  # Empty line before
    
    # Create border
    border = BoxChars.H * (width - 2)
    
    print(f"{Colors.BRIGHT_CYAN}{BoxChars.TL}{border}{BoxChars.TR}{Colors.NC}")
    
    # Center the title
    title_padding = (width - 2 - len(title)) // 2
    print(f"{Colors.BRIGHT_CYAN}{BoxChars.V}{Colors.NC} {Colors.BRIGHT_GREEN}{' ' * title_padding}{title}{' ' * (width - 2 - len(title) - title_padding)}{Colors.NC} {Colors.BRIGHT_CYAN}{BoxChars.V}{Colors.NC}")
    
    if subtitle:
        subtitle_padding = (width - 2 - len(subtitle)) // 2
        print(f"{Colors.BRIGHT_CYAN}{BoxChars.V}{Colors.NC} {Colors.YELLOW}{' ' * subtitle_padding}{subtitle}{' ' * (width - 2 - len(subtitle) - subtitle_padding)}{Colors.NC} {Colors.BRIGHT_CYAN}{BoxChars.V}{Colors.NC}")
    
    print(f"{Colors.BRIGHT_CYAN}{BoxChars.BL}{border}{BoxChars.BR}{Colors.NC}")
    print()  # Empty line after

def print_divider(width: int = 70, color: str = Colors.CYAN, char: str = BoxChars.LINE) -> None:
    """Print a horizontal divider"""
    print(f"{color}{char * width}{Colors.NC}")

def print_banner(title: str, message: str, banner_type: str = "info") -> None:
    """Print a banner with title and message"""
    
    banner_configs = {
        "success": {
            "color": Colors.BRIGHT_GREEN,
            "bg": Colors.BG_GREEN,
            "icon": "✨ SUCCESS ✨"
        },
        "error": {
            "color": Colors.BRIGHT_RED,
            "bg": Colors.BG_RED,
            "icon": "❌ ERROR ❌"
        },
        "warning": {
            "color": Colors.BRIGHT_YELLOW,
            "bg": Colors.BG_YELLOW,
            "icon": "⚠️  WARNING ⚠️"
        },
        "info": {
            "color": Colors.BRIGHT_CYAN,
            "bg": Colors.BG_CYAN,
            "icon": "💡 INFO 💡"
        }
    }
    
    config = banner_configs.get(banner_type, banner_configs["info"])
    banner_text = f"{config['icon']}\n\n{title}\n\n{message}"
    
    print()
    print_box(banner_text, config["color"])
    print()

# ============================================================================
# STATUS MESSAGE FUNCTIONS
# ============================================================================
def success(message: str, prefix: str = "") -> None:
    """Print success message with icon"""
    prefix_str = f"[{prefix}] " if prefix else ""
    print(f"{Colors.BRIGHT_GREEN}{Icons.SUCCESS}{Colors.NC} {prefix_str}{message}")

def error(message: str, prefix: str = "") -> None:
    """Print error message with icon"""
    prefix_str = f"[{prefix}] " if prefix else ""
    print(f"{Colors.BRIGHT_RED}{Icons.ERROR}{Colors.NC} {prefix_str}{message}")

def warning(message: str, prefix: str = "") -> None:
    """Print warning message with icon"""
    prefix_str = f"[{prefix}] " if prefix else ""
    print(f"{Colors.BRIGHT_YELLOW}{Icons.WARNING}{Colors.NC}  {prefix_str}{message}")

def info(message: str, prefix: str = "") -> None:
    """Print info message with icon"""
    prefix_str = f"[{prefix}] " if prefix else ""
    print(f"{Colors.BRIGHT_CYAN}{Icons.INFO}{Colors.NC}  {prefix_str}{message}")

def status(message: str, prefix: str = "") -> None:
    """Print status message with icon"""
    prefix_str = f"[{prefix}] " if prefix else ""
    print(f"{Colors.BLUE}{Icons.STATUS}{Colors.NC} {prefix_str}{message}")

def task_start(task_id: int, description: str) -> None:
    """Print task start message with beautiful formatting"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    box_width = 51  # Internal content width
    
    # Prepare content lines (plain text for measurement)
    title_plain = f"📋 TASK #{task_id} STARTED"
    time_plain = f"Time: {timestamp}"
    desc_display = description[:40] + ('...' if len(description) > 40 else '')
    task_plain = f"Task: {desc_display}"
    
    # Calculate visual widths (accounting for emoji = 2 chars)
    def visual_width(text):
        width = 0
        for char in text:
            if ord(char) > 0x1F300:  # Emoji range
                width += 2
            else:
                width += 1
        return width
    
    # Calculate padding (add 1 for space after │)
    title_visual = visual_width(title_plain)
    time_visual = visual_width(time_plain)
    task_visual = visual_width(task_plain)
    
    title_pad = box_width - title_visual - 1  # -1 for the space after │
    time_pad = box_width - time_visual - 1
    task_pad = box_width - task_visual - 1
    
    print()
    print(f"{Colors.BRIGHT_CYAN}╭{'─' * box_width}╮{Colors.NC}")
    print(f"{Colors.BRIGHT_CYAN}│{Colors.NC} {Icons.TASK} {Colors.BOLD}TASK #{task_id} STARTED{Colors.NC}{' ' * title_pad}{Colors.BRIGHT_CYAN}│{Colors.NC}")
    print(f"{Colors.BRIGHT_CYAN}│{Colors.NC} {Colors.GRAY}Time: {timestamp}{Colors.NC}{' ' * time_pad}{Colors.BRIGHT_CYAN}│{Colors.NC}")
    print(f"{Colors.BRIGHT_CYAN}│{Colors.NC} {Colors.WHITE}Task: {desc_display}{Colors.NC}{' ' * task_pad}{Colors.BRIGHT_CYAN}│{Colors.NC}")
    print(f"{Colors.BRIGHT_CYAN}╰{'─' * box_width}╯{Colors.NC}")
    print()

def task_complete(task_id: int, duration: float, result_file: str) -> None:
    """Print task completion message with beautiful formatting"""
    box_width = 51  # Internal content width
    duration_str = f"{duration:.1f}s"
    
    # Prepare content lines (plain text for measurement)
    title_plain = f"✓ TASK #{task_id} COMPLETED"
    duration_plain = f"Duration: {duration_str}"
    file_display = result_file[:35] + ('...' if len(result_file) > 35 else '')
    result_plain = f"Result: {file_display}"
    
    # Calculate visual widths (accounting for emoji = 2 chars)
    def visual_width(text):
        width = 0
        for char in text:
            if ord(char) > 0x1F300:  # Emoji range
                width += 2
            else:
                width += 1
        return width
    
    # Calculate padding (add 1 for space after │)
    title_visual = visual_width(title_plain)
    duration_visual = visual_width(duration_plain)
    result_visual = visual_width(result_plain)
    
    title_pad = box_width - title_visual - 1  # -1 for the space after │
    duration_pad = box_width - duration_visual - 1
    result_pad = box_width - result_visual - 1
    
    print()
    print(f"{Colors.BRIGHT_GREEN}╭{'─' * box_width}╮{Colors.NC}")
    print(f"{Colors.BRIGHT_GREEN}│{Colors.NC} {Icons.SUCCESS} {Colors.BOLD}TASK #{task_id} COMPLETED{Colors.NC}{' ' * title_pad}{Colors.BRIGHT_GREEN}│{Colors.NC}")
    print(f"{Colors.BRIGHT_GREEN}│{Colors.NC} {Colors.GRAY}Duration: {duration_str}{Colors.NC}{' ' * duration_pad}{Colors.BRIGHT_GREEN}│{Colors.NC}")
    print(f"{Colors.BRIGHT_GREEN}│{Colors.NC} {Colors.WHITE}Result: {file_display}{Colors.NC}{' ' * result_pad}{Colors.BRIGHT_GREEN}│{Colors.NC}")
    print(f"{Colors.BRIGHT_GREEN}╰{'─' * box_width}╯{Colors.NC}")
    print()

def llm_processing(duration: float) -> None:
    """Print LLM processing completion message"""
    print(f"{Colors.MAGENTA}[LLM]{Colors.NC} {Icons.LLM} Processing complete in {Colors.BRIGHT_WHITE}{duration:.1f}s{Colors.NC}")

def web_search(query: str, results_count: int, duration: float) -> None:
    """Print web search results message"""
    print(f"{Colors.BLUE}[SEARCH]{Colors.NC} {Icons.SEARCH} Found {Colors.BRIGHT_WHITE}{results_count}{Colors.NC} results for query in {Colors.BRIGHT_WHITE}{duration:.1f}s{Colors.NC}")

def memory_operation(operation: str, doc_count: int) -> None:
    """Print memory operation message"""
    print(f"{Colors.CYAN}[MEMORY]{Colors.NC} {Icons.MEMORY} {operation.title()} operation: {Colors.BRIGHT_WHITE}{doc_count}{Colors.NC} document(s)")

def notification_sent(subject: str) -> None:
    """Print notification sent message"""
    print(f"{Colors.YELLOW}[NOTIFICATION]{Colors.NC} {Icons.NOTIFICATION} {subject}")

# ============================================================================
# STARTUP BANNER
# ============================================================================
def print_startup_banner():
    """Print beautiful startup banner for the Agentic AI system"""
    
    # Box width (63 characters inside the borders)
    box_width = 63
    
    # ASCII Art Logo lines (without color codes for measurement)
    logo_lines = [
        "█████╗  ██████╗ ███████╗███╗   ██╗████████╗██╗ ██████╗",
        "██╔══██╗██╔════╝ ██╔════╝████╗  ██║╚══██╔══╝██║██╔════╝",
        "███████║██║  ███╗█████╗  ██╔██╗ ██║   ██║   ██║██║",
        "██╔══██║██║   ██║██╔══╝  ██║╚██╗██║   ██║   ██║██║",
        "██║  ██║╚██████╔╝███████╗██║ ╚████║   ██║   ██║╚██████╗",
        "╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═══╝   ╚═╝   ╚═╝ ╚═════╝",
    ]
    
    subtitle = "🤖 AUTONOMOUS AI RESEARCH LAB 🔒"
    
    # Build the logo with proper padding
    border = "═" * box_width
    logo_lines_formatted = []
    
    for line in logo_lines:
        line_len = len(line)
        padding_right = box_width - line_len - 2  # -2 for left padding
        logo_lines_formatted.append(
            f"{Colors.BRIGHT_CYAN}║{Colors.NC}  {Colors.BRIGHT_GREEN}{line}{Colors.NC}{' ' * padding_right}{Colors.BRIGHT_CYAN}║{Colors.NC}"
        )
    
    # Calculate subtitle padding
    subtitle_len = len(subtitle)  # Note: emoji counts as 2 in display but 1 in len, so we need visual length
    # For safety, let's calculate the visual width properly
    subtitle_visual_len = 0
    for char in subtitle:
        # Emoji characters typically have width of 2
        if ord(char) > 0x1F300:  # Emoji range
            subtitle_visual_len += 2
        else:
            subtitle_visual_len += 1
    
    subtitle_padding_left = (box_width - subtitle_visual_len) // 2
    subtitle_padding_right = box_width - subtitle_visual_len - subtitle_padding_left
    
    # Construct the full logo
    logo_lines_str = "\n".join(logo_lines_formatted)
    
    logo = f"""{Colors.BRIGHT_CYAN}╔{border}╗{Colors.NC}
{logo_lines_str}
{Colors.BRIGHT_CYAN}║{Colors.NC}{' ' * box_width}{Colors.BRIGHT_CYAN}║{Colors.NC}
{Colors.BRIGHT_CYAN}║{Colors.NC}{' ' * subtitle_padding_left}{Colors.BRIGHT_YELLOW}{subtitle}{Colors.NC}{' ' * subtitle_padding_right}{Colors.BRIGHT_CYAN}║{Colors.NC}
{Colors.BRIGHT_CYAN}╚{border}╝{Colors.NC}"""
    
    print(logo)
    
    # System info
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    info_box = f"""{Colors.WHITE}System Status: {Colors.BRIGHT_GREEN}ONLINE{Colors.NC}
{Colors.WHITE}Started: {Colors.BRIGHT_CYAN}{timestamp}{Colors.NC}
{Colors.WHITE}Mode: {Colors.BRIGHT_YELLOW}Development{Colors.NC}
{Colors.WHITE}API: {Colors.BRIGHT_BLUE}http://localhost:8000{Colors.NC}"""
    
    print_box(info_box, Colors.BRIGHT_CYAN, padding=3)
    
    print(f"\n{Colors.BRIGHT_GREEN}🚀 System initialized successfully!{Colors.NC}")
    print(f"{Colors.CYAN}🧪 Lab loop is active and processing tasks...{Colors.NC}")
    print()
    print_divider(70, Colors.GRAY, BoxChars.LINE)
    print()

# ============================================================================
# PROGRESS INDICATORS
# ============================================================================
def progress_bar(percentage: int, width: int = 40, show_percent: bool = True) -> str:
    """Generate a visual progress bar"""
    filled = int(percentage * width / 100)
    bar = f"{Colors.BRIGHT_GREEN}{'█' * filled}{Colors.CYAN}{'░' * (width - filled)}{Colors.NC}"
    
    if show_percent:
        return f"{Colors.CYAN}[{bar}{Colors.CYAN}] {Colors.BRIGHT_WHITE}{percentage:3d}%{Colors.NC}"
    else:
        return f"{Colors.CYAN}[{bar}{Colors.CYAN}]{Colors.NC}"

def processing_spinner(message: str = "Processing"):
    """Simple processing indicator (not animated, just shows status)"""
    print(f"{Colors.YELLOW}⚙️  {message}...{Colors.NC}")

# ============================================================================
# TESTING & DEMO
# ============================================================================
def demo():
    """Run a demo of all ASCII art functions"""
    print_startup_banner()
    
    time.sleep(1)
    
    print_header("ASCII Art Demo", "Testing All Functions")
    
    success("This is a success message", "TEST")
    error("This is an error message", "TEST") 
    warning("This is a warning message", "TEST")
    info("This is an info message", "TEST")
    status("This is a status message", "TEST")
    
    print()
    print_divider()
    print()
    
    task_start(1, "Testing the task display system")
    time.sleep(1)
    task_complete(1, 2.5, "test_result_file.txt")
    
    llm_processing(3.2)
    web_search("test query", 5, 1.8)
    memory_operation("add", 3)
    notification_sent("Test Complete")
    
    print()
    print(f"Progress example: {progress_bar(75)}")
    print()
    
    print_banner("Demo Complete", "All ASCII art functions tested successfully!", "success")

if __name__ == "__main__":
    demo()