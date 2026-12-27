import asyncio,unittest
from client import Client
from portable_session import trusted_address
from protocol import MAX_FRAME,ProtocolError
from server import Session
class PortableTests(unittest.IsolatedAsyncioTestCase):
    async def test_build_and_password_mismatch_then_reconnect(self):
        build='a'*64
        s=Session('private-password',build_id=build)
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=listener.sockets[0].getsockname()[1]
        a,b,c=Client(),Client(),Client()
        try:
            with self.assertRaisesRegex(ProtocolError,'build mismatch'):
                await c.connect('127.0.0.1',port,'Wrong','private-password',build_id='b'*64)
            with self.assertRaisesRegex(ProtocolError,'incorrect session password'):
                await c.connect('127.0.0.1',port,'Wrong','bad',build_id=build)
            await a.connect('127.0.0.1',port,'Host','private-password',build_id=build)
            await b.connect('127.0.0.1',port,'Guest','private-password',build_id=build)
            self.assertEqual((a.id,b.id),(1,2))
            token=b.token;await b.close()
            while s.players[2].writer is not None:await asyncio.sleep(.01)
            await c.connect('127.0.0.1',port,'Guest','private-password',resume=token,build_id=build)
            self.assertEqual(c.id,2)
        finally:
            await a.close();await b.close();await c.close()
            listener.close();await listener.wait_closed();await s.close()
    async def test_no_public_or_wildcard_address(self):
        for addr in ('127.0.0.1','192.168.1.1','10.5.2.3','172.16.0.1','100.64.5.6','fc00::1'):
            self.assertIsNotNone(trusted_address(addr))
        for addr in ('0.0.0.0','::','8.8.8.8','224.0.0.1','2001:4860:4860::8888'):
            with self.assertRaises(ValueError):trusted_address(addr)
