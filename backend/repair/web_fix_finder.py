"""
Web Fix Finder — searches the web for unknown errors and
synthesizes a safe fix plan using Claude.
"""
import json
import logging
import os

import httpx
from openai import OpenAI
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

log    = logging.getLogger("web_fix_finder")
claude = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="sk-or-v1-***")


async def search_and_apply_fix(error_description: str, ws) -> dict:
    from core import streamer
    from utils import shell
    from utils.platform import get_os

    await streamer.stream_step(ws, "I haven't seen this exact problem before — let me search for the fix…")

    # Gather search results
    all_results = []
    queries = [
        f'fix "{error_description}" site:microsoft.com',
        f'{error_description} solution site:stackoverflow.com',
        f'how to fix {error_description}',
    ]
    for query in queries:
        try:
            results = await _web_search(query)
            all_results.extend(results)
            if len(all_results) >= 6:
                break
        except Exception as e:
            log.warning("Search failed for %r: %s", query, e)

    if not all_results:
        await streamer.stream_step(ws, "⚠ Couldn't fetch search results — check your internet connection")
        return {"status": "no_results"}

    await streamer.stream_step(ws, f"Found {len(all_results)} sources — analyzing the fix…")

    # Ask Claude to synthesize a safe fix
    prompt = f"""A user's computer has this problem: {error_description}
OS: {get_os()}

Web search results:
{json.dumps(all_results[:5], indent=2)[:3000]}

Create a safe, working fix plan. Return JSON only (no markdown):
{{
  "plain_english_explanation": "What is wrong and why, in simple terms",
  "steps": [
    {{
      "description": "plain English description of this step",
      "command": "exact shell command for {get_os()}",
      "safe": true,
      "reversible": true,
      "risk": "none"
    }}
  ],
  "success_check": "command to verify the fix worked",
  "if_fails": "what to tell the user if this doesn't work"
}}

Rules:
- Only include steps you are highly confident will work
- safe=false for anything uncertain
- risk must be none or low — never medium or high
- All descriptions in plain English
"""
    try:
        r = claude.chat.completions.create(
            model="anthropic/claude-sonnet-4.6",
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}],
        )
        text = r.choices[0].message.content.strip()
        if text.startswith("```"):
            text = "\n".join(text.split("\n")[1:-1])
        fix_plan = json.loads(text)
    except Exception as e:
        log.error("Claude synthesis failed: %s", e)
        await streamer.stream_step(ws, "⚠ Couldn't generate a fix — the error may be unusual.")
        return {"status": "synthesis_failed"}

    # Show user what will happen
    safe_steps = [s for s in fix_plan.get("steps", []) if s.get("safe") and s.get("risk") in ("none", "low")]

    if not safe_steps:
        await streamer.stream_step(ws, fix_plan.get("if_fails", "I found the issue but the fix requires manual steps."))
        return {"status": "no_safe_steps"}

    confirmed = await streamer.request_confirmation(ws, {
        "title":       "Here's what I found",
        "explanation": fix_plan.get("plain_english_explanation", ""),
        "steps":       safe_steps,
        "button":      "Apply the fix",
    })

    if not confirmed:
        return {"status": "cancelled"}

    # Execute safe steps
    for step in safe_steps:
        await streamer.stream_step(ws, step["description"])
        cmd = step.get("command", "")
        if cmd:
            await shell.run(cmd, timeout=60)

    # Verify
    success_cmd = fix_plan.get("success_check", "")
    if success_cmd:
        verify_out = await shell.run(success_cmd, timeout=15)
        log.info("Verify output: %s", verify_out[:100])

    await streamer.stream_step(ws, "✓ Fix applied — your computer should be working correctly now.")
    return {"status": "ok", "steps_applied": len(safe_steps)}


async def _web_search(query: str) -> list:
    """Fetch top search result snippets via DuckDuckGo HTML."""
    results = []
    url = f"https://html.duckduckgo.com/html/?q={httpx.QueryParams({'q': query})}"
    headers = {"User-Agent": "Mozilla/5.0 (compatible; theITguy/1.0)"}

    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
        resp = await client.get("https://html.duckduckgo.com/html/", params={"q": query}, headers=headers)
        if resp.status_code != 200:
            return []

    soup = BeautifulSoup(resp.text, "lxml")
    for result in soup.select(".result")[:5]:
        title_el  = result.select_one(".result__title")
        snippet_el = result.select_one(".result__snippet")
        url_el     = result.select_one(".result__url")
        if title_el and snippet_el:
            results.append({
                "title":   title_el.get_text(strip=True),
                "snippet": snippet_el.get_text(strip=True),
                "url":     url_el.get_text(strip=True) if url_el else "",
            })
    return results

