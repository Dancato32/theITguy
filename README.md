# theITguy

> **AI Computer Doctor** — proactive monitoring + reactive repair, powered by Claude AI.

---

## What it does

**theITguy** sits quietly in your system tray and:

- **Watches your computer 24/7** — CPU, RAM, disk, temperature, startup apps, network
- **Sends plain-English alerts** when something needs attention — no jargon, ever
- **Fixes issues automatically** — one tap, with your approval
- **Answers plain-English questions** — type "my computer is slow" and it diagnoses the cause
- **Installs & updates software** — via winget / Homebrew / apt automatically
- **Searches the web** for fixes to errors it hasn't seen before

---

## Quick Start

### 1. Prerequisites
- Node.js 18+
- Python 3.10+
- An [Anthropic API key](https://console.anthropic.com/)

### 2. Install dependencies

```bash
cd task-pilot

# JavaScript dependencies
npm install

# Python dependencies
cd backend
pip install -r requirements.txt
cd ..
```

### 3. Configure your API key

Edit `backend/.env`:
```
ANTHROPIC_API_KEY=your_key_here
```

### 4. Run in development

```bash
npm run dev
```

This starts:
- Vite React dev server on port 5173
- Electron window (floating, always-on-top)
- Python FastAPI backend on port 8765

---

## Hotkey

**`Ctrl+Shift+Space`** — open theITguy from anywhere

---

## Architecture

```
Electron (floating window + system tray)
  └─ React UI ──WebSocket──▶ FastAPI (localhost:8765)
                                └─ Claude API
                                └─ psutil (system metrics)
                                └─ winget/brew/apt (software)
                                └─ SQLite (history)
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Required |
| `TASK_PILOT_PORT` | `8765` | Backend port |
| `MONITOR_INTERVAL_SECONDS` | `60` | How often to check |
| `CPU_ALERT_THRESHOLD` | `85` | % to trigger alert |
| `RAM_ALERT_THRESHOLD` | `88` | % to trigger alert |
| `DISK_ALERT_THRESHOLD` | `90` | % to trigger alert |
| `TEMP_ALERT_THRESHOLD` | `88` | °C to trigger alert |

---

## Project Structure

```
task-pilot/
├── electron/           Electron shell (window, tray, hotkey)
├── renderer/src/       React UI components
├── backend/
│   ├── core/           Monitor, planner, executor, streamer, memory
│   ├── diagnostic/     CPU, RAM, disk, network, processes, etc.
│   ├── repair/         Cleaner, installer, network, disk, web-fix
│   └── utils/          Shell wrapper, safety guard, platform detection
└── package.json
```

---

## Safety

Every command runs through **SafetyGuard** before execution:
- Hard-blocked commands (format, rm -rf /, etc.) are **never** run
- All system modifications require **user confirmation**
- Every action is logged to `backend/audit.log`
- Files are moved to trash (not deleted permanently)
