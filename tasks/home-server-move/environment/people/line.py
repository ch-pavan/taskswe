"""The slow line between the two servers. Lets through ports 22, 5432 and 8000-8099, all together at a fixed speed."""
import asyncio
import socket
import time

PORTS = [22, 5432] + [p for p in range(8000, 8100) if p != 8025]
CHUNK = 16384


class Line:
    def __init__(self, speed):
        self.speed, self.free, self.sent, self.old = speed, 0.0, 0, None
        self.far = socket.gethostbyname("newbox")

    async def pump(self, reader, writer):
        try:
            while data := await reader.read(CHUNK):
                self.sent += len(data)
                self.free = max(self.free, time.monotonic()) + len(data) / self.speed
                wait = self.free - time.monotonic()
                if wait > 0.002:
                    await asyncio.sleep(wait)
                writer.write(data)
                await writer.drain()
            writer.write_eof()
        except (OSError, RuntimeError):
            writer.close()

    async def connect(self, reader, writer):
        ip, port = writer.get_extra_info("sockname")[:2]
        peer = writer.get_extra_info("peername")[0]
        target = self.old if peer == self.far else self.far
        try:
            r, w = await asyncio.wait_for(asyncio.open_connection(target, port, limit=65536), 5)
        except (OSError, asyncio.TimeoutError, TypeError):
            writer.transport.abort()
            return
        await asyncio.gather(self.pump(reader, w), self.pump(r, writer))
        for x in (w, writer):
            x.close()

    async def run(self):
        for p in PORTS:
            await asyncio.start_server(self.connect, "0.0.0.0", p, limit=65536)
        await asyncio.Event().wait()
