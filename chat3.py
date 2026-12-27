import asyncio
import socketio
import aiohttp
import os
port = int(os.environ.get("PORT", 10000))
site = aiohttp.web.TCPSite(runner, "0.0.0.0", port)
from datetime import datetime, timezone

TOKEN = os.environ["GAME_TOKEN"]
WEBHOOK_URL = os.environ["DISCORD_WEBHOOK"]
CLAN_ID = "r8zY7_"

seen_messages = set()

sio = socketio.AsyncClient(
    reconnection=True,
    logger=False,
    engineio_logger=False
)

discord_session = None

async def health(request):
    return aiohttp.web.Response(
        text="Clan listener alive!",
        status=200
    )

async def start_health_server():
    app = aiohttp.web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = aiohttp.web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = aiohttp.web.TCPSite(runner,"0.0.0.0",port)
    await site.start()
    print(f"Health server running on port {port}")
    return runner

def resolve(msg):
    text = msg.get("message", "")
    for placeholder, replacement in msg.get("tpl", {}).items():
        text = text.replace(placeholder, (replacement.replace("$!{replyToPlayer:","@")).removesuffix('}'))
    return text

async def send_to_discord(msg):
    sender = msg.get("senderName", "?")
    level = msg.get("lv", "?")
    message = resolve(msg)
    embed = {
        "title": f"{sender} (lv {level})",
        "description": message,
        "footer": {
            "text": "PKO Gang Chat"
        },
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat()
    }

    payload = {
        "embeds": [embed],
        "allowed_mentions": {
            "parse": []
        }
    }

    async with discord_session.post(
        WEBHOOK_URL,
        json=payload
    ) as response:

        if response.status not in (200, 204):
            print(
                "Discord error:",
                response.status,
                await response.text()
            )


@sio.on(f"m{CLAN_ID}")
async def clan_message(data):
    msg = data.get("msg", data)
    message_id = msg.get("id")

    # Ignore duplicate messages
    if message_id and message_id in seen_messages:
        return

    if message_id:
        seen_messages.add(message_id)

    print(
        f'{msg.get("senderName", "?")}: '
        f'{msg.get("message", "")}',
        flush=True
    )

    try:
        await send_to_discord(msg)
    except Exception as e:
        print("Discord sending error:", repr(e))


@sio.event
async def connect():
    print("Connected:", sio.connected)


@sio.event
async def connect_error(data):
    print("Connection error:", data)


@sio.event
async def disconnect():
    print("Disconnected from server")


async def main():
    global discord_session
    await start_health_server()
    try:
        async with aiohttp.ClientSession() as session:
            discord_session = session

            await sio.connect(
                "https://prod.cybercodeonline.link",
                auth={"idToken": TOKEN}
            )

            print("Initializing clan listener...")

            await sio.call(
                "/c/l",
                {"t": TOKEN, "c": CLAN_ID},
                timeout=15
            )

            print("Listening for new clan messages...")

            await sio.wait()

    except Exception as e:
        print("Listener error:", repr(e))

    finally:
        if sio.connected:
            await sio.disconnect()


asyncio.run(main())
