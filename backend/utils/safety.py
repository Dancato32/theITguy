"""
SafetyGuard — blocks dangerous commands before execution.
Every shell command must pass through validate() first.
"""
import logging
import re

log = logging.getLogger("safety")

HARD_BLOCKED = [
    "rm -rf /",
    "format c:",
    "dd if=/dev/zero of=/dev/sd",
    ":(){:|:&};:",       # fork bomb
    "del /f /s /q c:\\windows\\system32",
    "del /f /s /q c:/windows/system32",
    "mkfs.",             # Linux format
    "fdisk",
    "diskpart",          # Windows disk partition tool (too dangerous bare)
    "shutdown /r /f",    # forced restart without confirmation
]

REQUIRES_CONFIRMATION_PATTERNS = [
    r"rm\s+-rf",
    r"sudo\s+rm",
    r"rmdir",
    r"del\s+/[fqs]",
    r"reg\s+delete",
    r"reg\s+add",
    r"pkill",
    r"killall",
    r"chkdsk.*\/f",
    r"fsck",
    r"sfc\s+/scannow",
    r"netsh\s+int\s+ip\s+reset",
    r"netsh\s+winsock\s+reset",
    r"ipconfig\s+/release",
    r"sc\s+stop",
    r"taskkill",
    r"wmic.*delete",
]


class BlockedCommandError(Exception):
    pass


class SafetyGuard:

    def validate(self, command: str) -> str:
        """
        Returns:
          'safe'              — ok to run
          'needs_confirmation'— prompt user first
          'blocked'           — never run this
        """
        cmd_lower = command.lower().strip()

        for blocked in HARD_BLOCKED:
            if blocked.lower() in cmd_lower:
                log.warning("HARD BLOCKED: %s", command[:100])
                raise BlockedCommandError(f"Blocked: {command[:80]}")

        for pattern in REQUIRES_CONFIRMATION_PATTERNS:
            if re.search(pattern, command, re.IGNORECASE):
                log.info("Needs confirmation: %s", command[:80])
                return "needs_confirmation"

        return "safe"

