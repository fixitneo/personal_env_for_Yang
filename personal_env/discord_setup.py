"""Create the text channels used by the Discord pipeline when a guild id is set."""

from __future__ import annotations

import httpx

from personal_env.config import channels, env, write_json, CONFIG


CHANNEL_NAMES = ("general", "command", "workspace", "search", "logs")


async def ensure_channels() -> dict:
    token = env("DISCORD_TOKEN")
    guild = env("DISCORD_GUILD_ID")
    if not token or not guild:
        return {"created": [], "skipped": "DISCORD_TOKEN 또는 DISCORD_GUILD_ID 없음"}
    current = channels()
    headers = {"Authorization": f"Bot {token}"}
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(f"https://discord.com/api/v10/guilds/{guild}/channels", headers=headers)
        response.raise_for_status()
        existing = response.json()
        by_name = {item.get("name"): str(item.get("id")) for item in existing if item.get("type") == 0}
        created = []
        for name in CHANNEL_NAMES:
            if current.get(name):
                continue
            if name in by_name:
                current[name] = by_name[name]
                continue
            created_response = await client.post(
                f"https://discord.com/api/v10/guilds/{guild}/channels",
                headers=headers,
                json={"name": name, "type": 0},
            )
            created_response.raise_for_status()
            payload = created_response.json()
            current[name] = str(payload.get("id") or "")
            created.append(name)
        if not current.get("notify"):
            current["notify"] = current.get("general", "")
    write_json(CONFIG / "channels.json", current)
    return {"created": created, "channels": current}
