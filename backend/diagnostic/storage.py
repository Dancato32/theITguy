"""
Storage diagnostics — what's eating disk space, duplicates, old downloads.
"""
import hashlib
import logging
import os
import time

log = logging.getLogger("diagnostic.storage")


def bytes_to_gb(b): return round(b / (1024 ** 3), 2)
def bytes_to_mb(b): return round(b / (1024 ** 2), 1)


async def diagnose_storage(ws=None) -> dict:
    from core import streamer
    from utils.platform import get_os
    import psutil

    results = {}
    if ws: await streamer.stream_status(ws, "Scanning your storage…")

    # Overall disk usage
    try:
        disk = psutil.disk_usage("C:\\" if get_os() == "windows" else "/")
        results["total_gb"]  = bytes_to_gb(disk.total)
        results["used_gb"]   = bytes_to_gb(disk.used)
        results["free_gb"]   = bytes_to_gb(disk.free)
        results["percent"]   = round(disk.percent, 1)
    except Exception:
        results["total_gb"] = results["used_gb"] = results["free_gb"] = 0

    if ws: await streamer.stream_status(ws, "Finding what's taking the most space…")
    results["largest_folders"] = scan_largest_folders()

    results["large_files"]    = scan_large_files(min_gb=0.5)
    results["old_downloads"]  = analyze_downloads()
    results["junk_estimate"]  = estimate_junk()

    if ws: await streamer.stream_status(ws, "Checking for duplicate files…")
    results["duplicates"] = find_duplicates(os.path.expanduser("~"), max_files=3000)

    return results


def scan_largest_folders() -> list:
    home = os.path.expanduser("~")
    dirs = [home] + [
        os.path.join(home, d)
        for d in ("Downloads", "Documents", "Desktop", "Videos", "Pictures", "Music")
    ]
    results = []
    for d in dirs:
        if os.path.isdir(d):
            size = _folder_size(d)
            results.append({
                "path":    d,
                "name":    os.path.basename(d),
                "size_gb": bytes_to_gb(size),
            })
    return sorted(results, key=lambda x: x["size_gb"], reverse=True)


def scan_large_files(min_gb: float = 0.5) -> list:
    home    = os.path.expanduser("~")
    min_b   = int(min_gb * 1024 ** 3)
    results = []
    for root, dirs, files in os.walk(home):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            try:
                fp   = os.path.join(root, f)
                size = os.path.getsize(fp)
                if size >= min_b:
                    results.append({
                        "path":    fp,
                        "name":    f,
                        "size_gb": bytes_to_gb(size),
                    })
            except OSError:
                pass
        if len(results) >= 30:
            break
    return sorted(results, key=lambda x: x["size_gb"], reverse=True)[:20]


def analyze_downloads() -> dict:
    downloads = os.path.expanduser("~/Downloads")
    if not os.path.isdir(downloads):
        return {"old_file_count": 0, "total_size_gb": 0, "files": []}
    cutoff    = time.time() - (365 * 24 * 3600)
    old_files = []
    for f in os.listdir(downloads):
        path = os.path.join(downloads, f)
        try:
            if os.path.getmtime(path) < cutoff:
                old_files.append({
                    "name":     f,
                    "size_mb":  bytes_to_mb(os.path.getsize(path)),
                    "age_days": int((time.time() - os.path.getmtime(path)) / 86400),
                })
        except OSError:
            pass
    total_mb = sum(f["size_mb"] for f in old_files)
    return {
        "old_file_count": len(old_files),
        "total_size_gb":  round(total_mb / 1024, 2),
        "files":          sorted(old_files, key=lambda x: x["size_mb"], reverse=True)[:20],
    }


def find_duplicates(path: str, max_files: int = 3000) -> list:
    size_map: dict = {}
    count = 0
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            if count >= max_files:
                break
            fp = os.path.join(root, f)
            try:
                size = os.path.getsize(fp)
                if size > 1024 * 1024:  # >1MB
                    size_map.setdefault(size, []).append(fp)
                    count += 1
            except OSError:
                pass

    duplicates = []
    for size, files in size_map.items():
        if len(files) < 2:
            continue
        hash_map: dict = {}
        for fp in files:
            try:
                h = hashlib.md5(open(fp, "rb").read(65536)).hexdigest()
                hash_map.setdefault(h, []).append(fp)
            except Exception:
                pass
        for h, dups in hash_map.items():
            if len(dups) > 1:
                duplicates.append({
                    "files":      dups,
                    "size_mb":    bytes_to_mb(size),
                    "wasted_mb":  bytes_to_mb(size * (len(dups) - 1)),
                })
    return duplicates[:20]


def estimate_junk() -> dict:
    import tempfile, shutil
    temp_size = _folder_size(tempfile.gettempdir())
    return {
        "temp_files_mb": bytes_to_mb(temp_size),
        "summary":       f"~{bytes_to_gb(temp_size):.1f}GB in temporary files",
    }


def _folder_size(path: str) -> int:
    total = 0
    try:
        for root, _, files in os.walk(path):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
    except Exception:
        pass
    return total


def get_os():
    from utils.platform import get_os as _get_os
    return _get_os()

