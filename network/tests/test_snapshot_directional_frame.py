"""Directional snapshot frame budget: legal Unicode/escaping and wire boundaries."""
import asyncio
import json
import unittest

from avatar_profile import validate_avatar
from battle_input_queue import MAX_OPTIONS, MAX_TARGETS
from battle_observation import MAX_HISTORY
from client import Client
from gameplay import Battle, MAX_FLAGS, validate_world
from protocol import MAX_FRAME, SMALL_FRAME, SNAPSHOT_FRAME, ProtocolError, receive, send
from server import Session


def raw(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')+b'\n'


def sized(kind, amount):
    value={'type':kind,'payload':''}
    value['payload']='x'*(amount-len(raw(value)))
    assert len(raw(value))==amount
    return value


class MemoryWriter:
    def __init__(self):self.rows=[]
    def write(self,data):self.rows.append(data)
    async def drain(self):pass


async def read(value, allowed=False):
    reader=asyncio.StreamReader(limit=MAX_FRAME)
    reader.feed_data(raw(value));reader.feed_eof()
    return await receive(reader,allow_snapshot=allowed)


class FrameBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def passes(self,kind,amount,allowed=False):
        value=sized(kind,amount);writer=MemoryWriter()
        await send(writer,value,allow_snapshot=allowed)
        self.assertEqual(writer.rows,[raw(value)])
        self.assertEqual(await read(value,allowed),value)

    async def refuses(self,kind,amount,allowed=False):
        value=sized(kind,amount);writer=MemoryWriter()
        with self.assertRaises(ProtocolError):await send(writer,value,allow_snapshot=allowed)
        self.assertEqual(writer.rows,[])
        with self.assertRaises(ProtocolError):await read(value,allowed)

    async def test_snapshot_budget_only_explicit_server_stream(self):
        self.assertEqual((SMALL_FRAME,SNAPSHOT_FRAME,MAX_FRAME),(4096,8192,65536))
        for amount in (SMALL_FRAME,SMALL_FRAME+1,SNAPSHOT_FRAME):
            await self.passes('snapshot',amount,True)
        await self.refuses('snapshot',SNAPSHOT_FRAME+1,True)
        await self.passes('snapshot',SMALL_FRAME)
        await self.refuses('snapshot',SMALL_FRAME+1)
        await self.refuses('snapshot',SNAPSHOT_FRAME)

    async def test_never_increase_command_or_existing_inventory_budget(self):
        # Even with client-side snapshot permission, all ordinary types stay
        # on the old small cap. Inventory types retain their existing cap.
        for allowed in (False,True):
            for kind in ('hello','position','world_patch','battle_input_open','unknown'):
                await self.passes(kind,SMALL_FRAME,allowed)
                await self.refuses(kind,SMALL_FRAME+1,allowed)
            await self.passes('guest_bag_update',MAX_FRAME,allowed)
            await self.refuses('guest_bag_update',MAX_FRAME+1,allowed)


def populate_bounded_state(session):
    limit=2**53-1
    for p in session.players.values():
        p.pos={'map_id':999999,'x':99999,'y':99999,'direction':8,'seq':limit}
        p.position_confirmed=False
        # Byte-capped avatar fields are still JSON escaped. All quotes are
        # printable and accepted by the existing local basename validator.
        p.avatar=validate_avatar({'actor':999999,'class_id':999999,'level':999,
                                  'name':chr(34)*40,'graphic':chr(34)*40,'index':7})
    for i in range(MAX_FLAGS):
        session.world.state['flags'][f'flag{i:02d}'+('x'*26)]=False
    session.world.state['revision']=limit
    validate_world(session.world.state)
    session.revision=limit-1 # broadcast increments once
    session.battle=Battle()
    # Long-lived observation/input sequence counters are legal near their
    # upper limits. Seed preceding counters, pass remaining real validators.
    observed=session.observed_battle
    observed.seq=limit-MAX_HISTORY-4
    observed.apply({'seq':observed.seq+1,'event':'start','troop':999999,'location':[999999,99999,99999],'guest_actor':999999,'host_left':True})
    for _ in range(MAX_HISTORY):
        observed.apply({'seq':observed.seq+1,'event':'action','side':'enemy','subject':999999,'item':999999})
    observed.apply({'seq':observed.seq+1,'event':'stats','stats':{
        'actors':[[999999-i,i,999999999,999999999,999999999,999999999,100,1000] for i in range(4)],
        'enemies':[[999999-i,i,999999999,999999999,999999999,999999999,100,1000] for i in range(8)]}})
    observed.apply({'seq':observed.seq+1,'event':'escape_failed','guest_actor':999999})
    observed.apply({'seq':observed.seq+1,'event':'audio','name':'B'*40,'volume':100,'pitch':150})
    queue=session.battle_input
    queue.last_id=limit-1
    options=[['item',999999-i,list(range(56,56+MAX_TARGETS)),999999] for i in range(MAX_OPTIONS)]
    queue.open(1,{'input_id':limit,'actor':999999,'options':options},observed,{1,2})
    queue.choose(2,{'input_id':limit,'kind':'item','item':999999,'target':63},observed,{1,2})


class SnapshotWireTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.session=Session('synthetic-password')
        self.listener=await asyncio.start_server(self.session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        self.port=self.listener.sockets[0].getsockname()[1]
        self.clients=[]

    async def asyncTearDown(self):
        for c in self.clients:await c.close()
        self.listener.close();await self.listener.wait_closed();await self.session.close()

    async def connect(self,slot):
        c=Client();self.clients.append(c)
        # 24 printable supplementary Unicode chars are valid player names,
        # and serialize to 96 UTF-8 bytes with ensure_ascii=False.
        name=chr(0x1F600)*24
        self.assertTrue(name.isprintable());self.assertEqual(len(name),24)
        await c.connect('127.0.0.1',self.port,name,'synthetic-password',expected_slot=slot)
        return c

    async def test_real_broadcast_and_client_reader_preserve_large_legal_snapshot(self):
        a,b=await self.connect(1),await self.connect(2)
        async with self.session.lock:
            populate_bounded_state(self.session)
            expected=self.session.snapshot()
            self.assertGreater(len(raw(expected)),SMALL_FRAME)
            self.assertLessEqual(len(raw(expected)),SNAPSHOT_FRAME)
            self.assertEqual(raw(expected).count(b'"position_ready":false'),2)
            await self.session.broadcast()
            expected=self.session.snapshot()
        for client in (a,b):
            async def find():
                while True:
                    message=await client.next_message()
                    if message.get('type')=='snapshot' and message.get('revision')==expected['revision']:
                        return message
            received=await asyncio.wait_for(find(),3)
            self.assertEqual(received,expected)
        self.assertEqual(self.session.online(),{1,2})
        print('Legal long-name escaped-avatar snapshot bytes:',len(raw(expected)))

    async def test_large_client_snapshot_rejected_before_application(self):
        # Raw caller cannot use server-only snapshot budget by supplying the
        # type field. It is rejected by direction before any command applies.
        c=await self.connect(1)
        c.writer.write(raw(sized('snapshot',SMALL_FRAME+1)));await c.writer.drain()
        async def rejected():
            while True:
                message=await c.next_message()
                if message.get('type')=='error':return message
        error=await asyncio.wait_for(rejected(),3)
        self.assertIn('frame exceeds message type limit',error['reason'])


if __name__=='__main__':unittest.main()
