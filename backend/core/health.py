"""
Shared health scoring logic — imported by both monitor.py and full_scan.py
to avoid circular imports.
"""


def detect_issues(snapshot: dict) -> list:
    issues = []

    cpu = snapshot.get("cpu", {})
    if cpu.get("usage", 0) > 85:
        issues.append({
            "id": "cpu_high", "severity": "warning",
            "category": "cpu",
            "description": f"Processor at {cpu['usage']:.0f}%",
            "plain_english": "Your processor is working very hard right now, which can slow everything down.",
            "why_it_matters": "High CPU usage makes your computer feel sluggish and can overheat it.",
            "value": cpu["usage"], "auto_fixable": True,
        })

    mem = snapshot.get("memory", {})
    if mem.get("percent", 0) > 88:
        issues.append({
            "id": "ram_high",
            "severity": "warning" if mem["percent"] < 95 else "critical",
            "category": "memory",
            "description": f"Memory at {mem['percent']:.0f}%",
            "plain_english": f"Your computer is running low on memory ({mem['percent']:.0f}% used).",
            "why_it_matters": "Low memory can cause apps to crash or freeze.",
            "value": mem["percent"], "auto_fixable": True,
        })

    for disk in snapshot.get("disk", []):
        if disk.get("percent", 0) > 90:
            sev = "critical" if disk["percent"] > 95 else "warning"
            issues.append({
                "id": f"disk_full_{disk.get('drive','C').replace(':','').replace('/','_')}",
                "severity": sev, "category": "disk",
                "description": f"Storage {disk.get('drive','C:')} at {disk['percent']:.0f}%",
                "plain_english": f"Your storage is {disk['percent']:.0f}% full — almost no room left.",
                "why_it_matters": "A full disk slows your computer and prevents saving files.",
                "value": disk["percent"], "free_gb": disk.get("free_gb", 0),
                "auto_fixable": True,
            })

    for temp in snapshot.get("temps", []):
        if temp.get("celsius", 0) > 88:
            sev = "critical" if temp["celsius"] > 95 else "warning"
            issues.append({
                "id": f"temp_high_{temp.get('label','cpu').replace(' ','_')}",
                "severity": sev, "category": "temperature",
                "description": f"{temp.get('label','CPU')} at {temp['celsius']:.0f}°C",
                "plain_english": f"Your computer is running hot ({temp['celsius']:.0f}°C).",
                "why_it_matters": "Overheating can shorten your computer's lifespan.",
                "value": temp["celsius"], "auto_fixable": False,
            })

    startups = snapshot.get("startup_apps", [])
    if len(startups) > 25:
        issues.append({
            "id": "startup_bloat", "severity": "warning", "category": "startup",
            "description": f"{len(startups)} programs start with your computer",
            "plain_english": f"You have {len(startups)} programs starting automatically — this slows your boot time.",
            "why_it_matters": "Unnecessary startup programs make your computer slow to start.",
            "value": len(startups), "auto_fixable": True,
        })

    sec = snapshot.get("security", {})
    analysis = sec.get("analysis", {})
    threats = analysis.get("findings", [])
    if threats and analysis.get("threat_level") in ["medium", "high"]:
        issues.append({
            "id": "virus_detected",
            "severity": "critical",
            "category": "security",
            "description": f"Found {len(threats)} security threats",
            "plain_english": "I found viruses or suspicious programs running on your computer.",
            "why_it_matters": "Viruses can steal your data, show popups, or damage your computer.",
            "value": len(threats),
            "auto_fixable": True,
        })

    return issues


def calculate_health_score(data: dict) -> int:
    score = 100

    cpu_pct = data.get("cpu", {}).get("usage", 0)
    if cpu_pct > 90:    score -= 25
    elif cpu_pct > 75:  score -= 10

    ram_pct = data.get("memory", {}).get("percent", 0)
    if ram_pct > 90:    score -= 25
    elif ram_pct > 80:  score -= 10

    for disk in data.get("disk", []):
        pct = disk.get("percent", 0)
        if pct > 95:    score -= 30
        elif pct > 90:  score -= 15

    for temp in data.get("temps", []):
        c = temp.get("celsius", 0)
        if c > 90:      score -= 20
        elif c > 80:    score -= 8

    n_startups = len(data.get("startup_apps", []))
    if n_startups > 30:   score -= 10
    elif n_startups > 20: score -= 5

    sec = data.get("security", {}).get("analysis", {})
    if sec.get("threat_level") == "high":
        score -= 40
    elif sec.get("threat_level") == "medium":
        score -= 20

    score -= len(data.get("issues", [])) * 3
    return max(0, min(100, score))

