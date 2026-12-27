"""Keep a local bridge alive only while its explicitly launched game lives."""
import asyncio

async def guard_game(process, bridge_task, poll_interval=0.10):
    """Return when the game exits or bridge fails. Never terminate the game."""
    try:
        while process.poll() is None:
            if bridge_task.done():
                return bridge_task.result()
            await asyncio.sleep(poll_interval)
        return process.returncode
    finally:
        if not bridge_task.done():
            bridge_task.cancel()
            await asyncio.gather(bridge_task,return_exceptions=True)
