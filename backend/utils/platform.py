"""OS/platform detection and command routing."""
import platform
import shutil


def get_os() -> str:
    s = platform.system()
    if s == "Windows": return "windows"
    if s == "Darwin":  return "macos"
    return "linux"


def get_package_manager() -> dict:
    os_type = get_os()

    if os_type == "windows":
        if shutil.which("winget"):
            return {"manager": "winget", "available": True}
        elif shutil.which("choco"):
            return {"manager": "choco", "available": True}
        else:
            return {"manager": "winget", "available": False, "note": "winget not found — install Windows Package Manager"}

    elif os_type == "macos":
        if shutil.which("brew"):
            return {"manager": "brew", "available": True}
        return {"manager": "brew", "available": False, "note": "Homebrew not installed"}

    else:  # linux
        for mgr in ["apt", "dnf", "pacman", "zypper", "snap"]:
            if shutil.which(mgr):
                return {"manager": mgr, "available": True}
        return {"manager": "apt", "available": False}


def is_windows() -> bool: return get_os() == "windows"
def is_macos()   -> bool: return get_os() == "macos"
def is_linux()   -> bool: return get_os() == "linux"

