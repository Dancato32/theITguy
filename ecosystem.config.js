module.exports = {
  apps: [
    {
      // Python FastAPI backend — the ARIA brain
      name: "aria-backend",
      script: "python",
      args: "backend/main.py",
      cwd: "C:\\Users\\danie\\ITGUY\\task-pilot",
      interpreter: "none",
      watch: false,
      autorestart: true,
      max_restarts: 10,
      restart_delay: 3000,
      env: {
        PYTHONUNBUFFERED: "1",
      },
      error_file: "C:\\Users\\danie\\aria\\logs\\aria-backend-error.log",
      out_file:   "C:\\Users\\danie\\aria\\logs\\aria-backend-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    }
  ]
}

