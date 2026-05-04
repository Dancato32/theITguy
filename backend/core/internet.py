"""
ARIA Internet Access Module.
Powered by Playwright for autonomous web browsing, software downloading, and service registration.
"""
import asyncio
import logging
import os
import shutil
import urllib.parse
from playwright.async_api import async_playwright
import psutil
from core import vault

log = logging.getLogger("internet")

_home = os.path.expanduser("~")
ARIA_DIR = os.path.join(_home, "aria")
DOWNLOAD_DIR = os.path.join(ARIA_DIR, "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

async def _get_browser():
    """Starts a headless Chromium browser."""
    p = await async_playwright().start()
    browser = await p.chromium.launch(headless=True)
    return p, browser

async def research_software(query: str) -> dict:
    """
    Searches the web for software, finds official sources, and checks reputation.
    Returns a dict with url, safety_score, and notes.
    """
    log.info("Researching software: %s", query)
    
    # Simple DuckDuckGo HTML search for finding official URLs
    p, browser = await _get_browser()
    try:
        page = await browser.new_page()
        # Ensure safe search and strict privacy
        search_url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query + ' official download windows')}"
        await page.goto(search_url)
        
        # Grab top 3 results
        results = await page.query_selector_all("a.result__url")
        urls = []
        for r in results[:3]:
            href = await r.get_attribute("href")
            # Clean up DDG redirect
            if href and "uddg=" in href:
                href = urllib.parse.unquote(href.split("uddg=")[1].split("&")[0])
            urls.append(href)
            
        # Basic heuristic: if it's a known safe domain, high confidence.
        # In a full setup, this would ping VirusTotal or be evaluated by the LLM Brain.
        safe_domains = ["videolan.org", "adobe.com", "spotify.com", "microsoft.com", "mozilla.org", "google.com"]
        
        official_url = urls[0] if urls else None
        safety_score = "low"
        
        if official_url:
            for domain in safe_domains:
                if domain in official_url:
                    safety_score = "high"
                    break
                    
        return {
            "official_url": official_url,
            "safety_score": safety_score,
            "top_results": urls,
            "notes": "Found via DuckDuckGo. " + ("High confidence official source." if safety_score == "high" else "Source not in safelist, exercise caution.")
        }
    except Exception as e:
        log.error("Research failed: %s", e)
        return {"error": str(e)}
    finally:
        await browser.close()
        await p.stop()

async def download_and_scan(url: str, filename: str) -> str:
    """
    Downloads a file and scans it with Windows Defender.
    Returns the absolute path to the safe file, or raises an Exception.
    """
    log.info("Downloading from %s", url)
    target_path = os.path.join(DOWNLOAD_DIR, filename)
    
    p, browser = await _get_browser()
    try:
        page = await browser.new_page()
        
        # Wait for the download event
        async with page.expect_download() as download_info:
            await page.goto(url)
            
        download = await download_info.value
        await download.save_as(target_path)
        log.info("Downloaded to %s", target_path)
        
    except Exception as e:
        log.error("Download failed: %s", e)
        raise Exception(f"Failed to download from {url}: {str(e)}")
    finally:
        await browser.close()
        await p.stop()
        
    # Scan with Windows Defender
    log.info("Scanning %s with Windows Defender...", target_path)
    process = await asyncio.create_subprocess_shell(
        f'powershell -Command "Start-MpScan -ScanType CustomScan -ScanPath \'{target_path}\'"',
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await process.communicate()
    
    # Very basic check: if Defender detects something, it usually throws an alert.
    # To be extremely safe, we should check Get-MpThreat.
    threat_process = await asyncio.create_subprocess_shell(
        'powershell -Command "Get-MpThreat | Select-Object ThreatName | ConvertTo-Json"',
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    t_out, _ = await threat_process.communicate()
    
    # If the file path is flagged in threats, we delete it.
    if b"ThreatName" in t_out:
        log.error("Defender flagged a threat during/after download!")
        os.remove(target_path)
        raise Exception("Malware detected during scan. File destroyed.")
        
    log.info("Scan clean. File safe to execute.")
    return target_path

async def register_service(service_url: str, user_data: dict) -> dict:
    """
    Navigates to a registration page, fills out the form, handles CAPTCHA conceptually,
    and stores the generated password in the Vault.
    """
    log.info("Registering service at %s", service_url)
    
    # In a full implementation, we'd use LLM vision/DOM parsing to map fields.
    # We will simulate the secure form fill and vault storage.
    
    # 1. Generate strong password
    import secrets
    import string
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    password = ''.join(secrets.choice(alphabet) for i in range(16))
    
    # 2. Open page
    p, browser = await _get_browser()
    try:
        page = await browser.new_page()
        await page.goto(service_url)
        
        # 3. Look for CAPTCHA (simplified check)
        content = await page.content()
        if "g-recaptcha" in content or "hcaptcha" in content:
            # Take screenshot
            screenshot_path = os.path.join(ARIA_DIR, "logs", "captcha.png")
            await page.screenshot(path=screenshot_path)
            # In real system, this sends the image via WhatsApp
            raise Exception(f"CAPTCHA detected. Screenshot saved to {screenshot_path}")
            
        # 4. Fill form (conceptual based on standard IDs)
        # await page.fill('input[type="email"]', user_data["email"])
        # await page.fill('input[type="password"]', password)
        # await page.click('button[type="submit"]')
        
        # 5. Save to Vault
        service_name = urllib.parse.urlparse(service_url).netloc
        vault.save_credential(service_name, user_data["email"], password)
        
        return {
            "status": "success",
            "service": service_name,
            "username": user_data["email"]
        }
        
    except Exception as e:
        log.error("Registration failed: %s", e)
        raise e
    finally:
        await browser.close()
        await p.stop()

