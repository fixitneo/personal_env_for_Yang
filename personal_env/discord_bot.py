"""Discord output pipeline for chat, search, code, files, and approved PC actions."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import discord
from discord.ext import commands

from personal_env.briefing import short_reply
from personal_env.config import (
    allowed_user_ids,
    channels,
    env,
    feature,
    load_env,
    model,
    prompts,
)
from personal_env.file_tasks import render_sort_report, sort_inbox
from personal_env.image_router import describe_image, generate_image
from personal_env.llm import LLMError, chat, parse_json_object
from personal_env.memory import format_history, remember
from personal_env.pc_agent import run_capability
from personal_env.search_facade import search

logger = logging.getLogger(__name__)
load_env()

INTENTS = {
    "CHAT": "chat",
    "SEARCH": "search",
    "CODE": "code",
    "PC": "pc",
    "FILE": "file",
}


def chunk_text(text: str, size: int = 1800) -> list[str]:
    body = text or ""
    if len(body) <= size:
        return [body or "(빈 응답)"]
    parts = []
    while body:
        parts.append(body[:size])
        body = body[size:]
    return parts


def channel_role(channel_id: int) -> str:
    mapping = channels()
    identifier = str(channel_id)
    for role, value in mapping.items():
        if value and value == identifier:
            return role
    if not any(mapping.values()):
        return "general"
    return ""


def allowed(user_id: int) -> bool:
    allow = allowed_user_ids()
    return bool(allow) and user_id in allow


async def classify(text: str) -> str:
    try:
        raw = await chat(model("classify"), prompts()["classify"], text, temperature=0)
        intent = str(parse_json_object(raw).get("intent") or "CHAT").upper()
    except (LLMError, ValueError, KeyError):
        intent = "CHAT"
    return intent if intent in INTENTS else "CHAT"


def create_bot() -> commands.Bot:
    intents = discord.Intents.default()
    intents.message_content = True
    bot = commands.Bot(command_prefix="!", intents=intents)

    @bot.event
    async def on_ready():
        logger.info("discord connected as %s", bot.user)
        notify = channels().get("notify") or channels().get("general")
        if notify and notify.isdigit():
            channel = bot.get_channel(int(notify))
            if channel:
                await channel.send("온라인. 모델 프로필이 적용된 상태입니다.")

    @bot.command(name="explain")
    async def explain_command(ctx):
        if not allowed(ctx.author.id):
            return
        for part in chunk_text(short_reply()):
            await ctx.send(part)

    @bot.command(name="status")
    async def status_command(ctx):
        if not allowed(ctx.author.id):
            return
        from personal_env.config import active_config

        active = active_config()
        whisper = active.get("whisper") or {}
        await ctx.send(
            f"profile `{active.get('profile')}`\n"
            f"chat `{model('chat')}` command `{model('command')}` code `{model('code')}`\n"
            f"search `{model('search')}` openclaw `{model('openclaw')}`\n"
            f"whisper `{whisper.get('model')}` {whisper.get('device')} {whisper.get('compute_type')}"
        )

    @bot.command(name="image")
    async def image_command(ctx, *, prompt: str):
        if not allowed(ctx.author.id):
            return
        result = await generate_image(prompt)
        if not result.get("success"):
            await ctx.send(str(result.get("error"))[:1800])
            return
        await ctx.send(f"생성 출처: {result.get('source')}", file=discord.File(result["path"]))

    @bot.command(name="search")
    async def search_command(ctx, *, query: str):
        if not allowed(ctx.author.id):
            return
        result = await search(query)
        for part in chunk_text(result.render()):
            await ctx.send(part)

    @bot.command(name="approve")
    async def approve_command(ctx, code: str):
        if not allowed(ctx.author.id):
            return
        path = Path(__file__).resolve().parents[1] / "data" / "approvals" / f"{code}.json"
        if not path.exists():
            await ctx.send("승인 코드가 없습니다.")
            return
        payload = json.loads(path.read_text(encoding="utf-8"))
        if int(payload.get("user_id") or 0) != ctx.author.id:
            await ctx.send("요청한 계정만 승인할 수 있습니다.")
            return
        result = run_capability(str(payload.get("capability")), str(payload.get("target") or ""))
        path.unlink(missing_ok=True)
        await ctx.send(str(result.get("output"))[:1800])

    @bot.event
    async def on_message(message: discord.Message):
        if message.author.bot:
            return
        await bot.process_commands(message)
        if message.content.startswith("!"):
            return
        if not allowed(message.author.id):
            return
        role = channel_role(message.channel.id)
        if role in {"", "logs", "openclaw_notice"}:
            return
        if role == "logs":
            return
        try:
            async with message.channel.typing():
                if message.attachments and feature("image"):
                    attachment = message.attachments[0]
                    if attachment.content_type and attachment.content_type.startswith("image/"):
                        data = await attachment.read()
                        described = await describe_image(data, message.content or "이미지를 설명하세요.", attachment.content_type)
                        text = described.get("text") or described.get("error") or "이미지 처리 실패"
                        for part in chunk_text(str(text)):
                            await message.channel.send(part)
                        return
                await route_message(message, role)
        except Exception as exc:
            logger.exception("message failed")
            await message.channel.send(f"처리 실패: {exc}"[:1800])

    return bot


async def route_message(message: discord.Message, role: str) -> None:
    text = message.content.strip()
    history = format_history(str(message.channel.id))
    if role == "command":
        answer = await chat(model("command"), prompts()["command"], f"{history}\n\n{text}", temperature=0.2)
        await send_and_remember(message, answer)
        return
    if role == "search":
        result = await search(text, mode="quality" if feature("reviewer") else "balanced")
        await send_and_remember(message, result.render())
        return
    intent = await classify(text)
    if role == "workspace" and intent == "CHAT":
        intent = "CODE"
    if intent == "SEARCH":
        result = await search(text)
        await send_and_remember(message, result.render())
        return
    if intent == "CODE":
        answer = await chat(model("code"), prompts()["code"], text, temperature=0.1)
        if feature("reviewer") and model("review") != model("code"):
            answer = await chat(model("review"), prompts()["review"], answer, temperature=0)
        await send_and_remember(message, answer)
        return
    if intent == "FILE":
        report = await sort_inbox(apply=False)
        await send_and_remember(message, render_sort_report(report))
        return
    if intent == "PC":
        await request_pc(message, text)
        return
    answer = await chat(model("chat"), prompts()["chat"], f"{history}\n\n{text}", temperature=0.4)
    await send_and_remember(message, answer)


async def request_pc(message: discord.Message, text: str) -> None:
    if feature("openclaw"):
        notice = (
            "PC 조작의 기본 경로는 OpenClaw입니다. "
            "`openclaw configure --section channels` 로 연결한 채널을 사용하세요. "
            "로컬 기능이 필요하면 승인 코드를 만든 뒤 `!approve 코드` 로 실행합니다."
        )
    else:
        notice = "OpenClaw가 꺼져 있습니다. 로컬 기능은 승인 뒤에만 실행합니다."
    try:
        raw = await chat(model("classify"), prompts()["pc"], text, temperature=0)
        payload = parse_json_object(raw)
    except (LLMError, ValueError, KeyError):
        await message.channel.send(notice)
        return
    capability = str(payload.get("capability") or "")
    target = str(payload.get("target") or "")
    code = f"{message.id % 100000:05d}"
    path = Path(__file__).resolve().parents[1] / "data" / "approvals"
    path.mkdir(parents=True, exist_ok=True)
    (path / f"{code}.json").write_text(
        json.dumps({"user_id": message.author.id, "capability": capability, "target": target}, ensure_ascii=False),
        encoding="utf-8",
    )
    await message.channel.send(f"{notice}\n요청: `{capability}` `{target}`\n승인: `!approve {code}`")


async def send_and_remember(message: discord.Message, text: str) -> None:
    remember(str(message.channel.id), "user", message.content)
    remember(str(message.channel.id), "assistant", text)
    for part in chunk_text(text):
        await message.channel.send(part)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    token = env("DISCORD_TOKEN")
    if not token:
        raise SystemExit(".env 에 DISCORD_TOKEN 이 없습니다.")
    if not allowed_user_ids():
        raise SystemExit(".env 에 DISCORD_ALLOWED_USER_IDS 가 없습니다.")
    create_bot().run(token)


if __name__ == "__main__":
    main()
