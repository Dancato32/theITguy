"""
Weekly health report cron job.
Runs every Sunday at 9 AM to text the user a system summary.
"""
import logging
import os

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from core import whatsapp
from diagnostic import full_scan

log = logging.getLogger("weekly_report")

async def send_weekly_report():
    log.info("Generating weekly report...")
    
    # 1. Get system snapshot
    snapshot = await full_scan.quick_check()
    score = snapshot.get("health_score", 100)
    
    # 2. Read audit logs
    audit_file = os.path.join(os.path.expanduser("~"), "aria", "logs", "audit.log")
    logs_text = ""
    if os.path.exists(audit_file):
        with open(audit_file, "r") as f:
            lines = f.readlines()[-100:] # Last 100 actions
            logs_text = "".join(lines)
            
    # 3. Generate summary via Claude using IT guy persona
    prompt = f"""
    You are the computer's dry, competent IT agent. 
    It is Sunday morning at 9am, time for the weekly health report.
    
    System Score: {score}/100
    Disk space free: {snapshot.get('disk', [{}])[0].get('free_gb', 0)} GB
    
    Recent Actions Log:
    {logs_text}
    
    Write a brief text message to the user summarizing the week. 
    If the score is good and logs are quiet, just say it was an easy week. 
    If you fixed a lot of stuff, mention it casually. 
    
    Personality Rules:
    Calm, competent, sarcastic, straight to the point. 
    No bullet points. No corporate speak. Write like a text message.
    """
    
    try:
        r = whatsapp.ai_client.chat.completions.create(
            model="anthropic/claude-sonnet-4.6",
            max_tokens=250,
            messages=[{"role": "user", "content": prompt}],
        )
        report_text = r.choices[0].message.content.strip()
        await whatsapp.send_message(f"Weekly Report:\n{report_text}")
    except Exception as e:
        log.error("Failed to generate weekly report: %s", e)

def start_scheduler():
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        send_weekly_report, 
        CronTrigger(day_of_week="sun", hour=9, minute=0)
    )
    scheduler.start()
    log.info("Weekly report scheduler started.")

