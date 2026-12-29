import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from bridge import run_bridge,write_atomic
from client import Client
from gameplay import CommandError
from map_signals import MapSignals
from map_signal_ipc import encode_signals,read_signal_command
from protocol import MAX_FRAME,ProtocolError
from server import Session


def player(x=2,y=3,m=7):
    return SimpleNamespace(writer=object(),pos=dict(map_id=m,x=x,y=y))


def cmd(s='test1',kind='here',m=7,x=2,y=3,**fields):
    return dict(type='signal_send',request_id='r',signal_id=s,signal_kind=kind,map_id=m,x=x,y=y,**fields)


QUERY=dict(type='signal_status',request_id='q')


class StateTests(unittest.TestCase):
    def setUp(self):
        self.now=4.0
        self.s=MapSignals(lambda:self.now)
        self.players={1:player(),2:player(10,11)}

    def q(self,slot):return self.s.status(slot,QUERY,self.players)['signal']

    def send(self,slot=1,**kw):return self.s.submit(slot,cmd(**kw),self.players)

    def test_roles_only_receive_peer_and_fixed_point(self):
        self.assertTrue(self.send())
        self.assertEqual(self.q(2),dict(id='1',kind='here',map_id=7,x=2,y=3,remaining_ms=8000))
        self.assertIsNone(self.q(1))
        self.assertTrue(self.send(2,s='guest1',kind='danger',x=10,y=11))
        self.players[1].pos['x']=4
        self.assertEqual(self.q(2)['x'],2)
        self.assertEqual(self.q(1)['kind'],'danger')

    def test_rate_duplicate_and_expiry(self):
        self.assertTrue(self.send())
        self.now+=1
        self.assertFalse(self.send())
        self.assertEqual(self.q(2)['remaining_ms'],7000)
        with self.assertRaisesRegex(CommandError,'rate'):self.send(s='test2')
        self.now+=1
        self.assertTrue(self.send(s='test2',kind='wait'))
        self.assertFalse(self.send()) # old ID cannot resurrect after a newer cue
        self.assertEqual(self.q(2)['kind'],'wait')
        self.now+=8
        self.assertIsNone(self.q(2))
        self.assertEqual(self.s.active,{})

    def test_off_map_disconnect_and_transition_clear(self):
        self.players[2].pos['map_id']=8
        with self.assertRaisesRegex(CommandError,'same map'):self.send()
        self.players[2].pos['map_id']=7
        self.assertTrue(self.send())
        self.players[2].writer=None
        self.assertIsNone(self.q(2))
        with self.assertRaisesRegex(CommandError,'same map'):self.send(s='test2')
        self.s.clear_active();self.players[2].writer=object()
        self.assertIsNone(self.q(2))
        self.assertFalse(self.send())
        with self.assertRaisesRegex(CommandError,'rate'):self.send(s='test2')

    def test_invalid_signal_fields_never_mutate_state(self):
        for fields in (dict(kind='text'),dict(kind=['here']),dict(s='a\nb'),dict(s='a'*33),dict(m=True),dict(m=0),dict(x=-1),dict(x=100000),dict(y='3'),dict(y=False),dict(player_id=2),dict(content='arbitrary text')):
            with self.subTest(fields=fields),self.assertRaises(CommandError):self.send(**fields)
        for fields in (dict(m=8),dict(x=3),dict(y=4)):
            with self.subTest(fields=fields),self.assertRaisesRegex(CommandError,'position changed'):self.send(**fields)
        with self.assertRaises(CommandError):self.s.submit(1,dict(cmd(),request_id=None),self.players)
        self.assertEqual(self.s.active,{})
        self.assertEqual(self.s.last_sent,{})
        with self.assertRaises(CommandError):self.s.status(2,dict(QUERY,text='not allowed'),self.players)


class IPCtests(unittest.TestCase):
    def test_fresh_valid_and_malformed_commands(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'signal-command.tsv'
            p.write_bytes(b'BS2SIGNAL1\ttest1\there\t7\t2\t3\n')
            stamp=p.stat().st_mtime
            self.assertEqual(read_signal_command(p,now=stamp),dict(signal_id='test1',signal_kind='here',map_id=7,x=2,y=3))
            self.assertIsNone(read_signal_command(p,now=stamp+2.01))
            self.assertIsNone(read_signal_command(p,now=stamp-1))
            for raw in (b'BS2SIGNAL1\ttest1\there\t7\t2\t3',b'BS2SIGNAL1\ttest1\ttext\t7\t2\t3\n',b'BS2SIGNAL1\ttest1\there\t7\t2\t-3\n',b'BS2SIGNAL1\ttest1\there\t7\t02\t3\nextra\n',b'BS2SIGNAL1\ttest1\there\t7\t2\t3\r\n',b'x'*161+b'\n',b'BS2SIGNAL1\t\xff\there\t7\t2\t3\n'):
                p.write_bytes(raw)
                self.assertIsNone(read_signal_command(p,now=p.stat().st_mtime),raw)

    def test_encode_fails_closed(self):
        valid={'type':'signal_status','signal':dict(id='1',kind='danger',map_id=7,x=1,y=2,remaining_ms=1000)}
        self.assertEqual(encode_signals('online',2,valid),'BS2SIGNAL1\tonline\t2\n1\tdanger\t7\t1\t2\t1000\n')
        self.assertEqual(encode_signals('offline',2,valid),'BS2SIGNAL1\toffline\t2\n')
        for k,v in (('kind',' arbitrary'),('x',True),('map_id',0),('remaining_ms',0),('remaining_ms',8001),('id','\nunsafe'),('extra','text')):
            bad=dict(valid,signal=dict(valid['signal'],**{k:v}))
            self.assertEqual(encode_signals('online',2,bad),'BS2SIGNAL1\tonline\t2\n')


class WireTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.s=Session()
        self.server=await asyncio.start_server(self.s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        self.port=self.server.sockets[0].getsockname()[1]
        self.clients=[]

    async def asyncTearDown(self):
        for c in self.clients:await c.close()
        self.server.close();await self.server.wait_closed();await self.s.close()

    async def connect(self,name,token=None):
        c=Client();self.clients.append(c)
        await c.connect('127.0.0.1',self.port,name,resume=token)
        return c

    async def wait_for(self,predicate):
        async def loop():
            while not predicate():await asyncio.sleep(.02)
        await asyncio.wait_for(loop(),4)

    async def test_real_wire_same_map_and_disconnect(self):
        a=await self.connect('A');b=await self.connect('B')
        await a.move(7,2,3,6);await b.move(7,10,11,4)
        await self.wait_for(lambda:self.s.players[1].pos and self.s.players[2].pos)
        rev=self.s.revision;snap=self.s.snapshot()
        ack=await a.world_request('signal_send',signal_id='test1',signal_kind='danger',map_id=7,x=2,y=3)
        self.assertTrue(ack['changed'])
        self.assertEqual(self.s.revision,rev)
        self.assertEqual(self.s.snapshot(),snap)
        q=await b.world_request('signal_status')
        self.assertEqual(q['signal']['kind'],'danger')
        self.assertIsNone((await a.world_request('signal_status'))['signal'])
        await b.move(8,10,11,4)
        await self.wait_for(lambda:self.s.players[2].pos['map_id']==8)
        self.assertIsNone((await b.world_request('signal_status'))['signal'])
        await b.move(7,10,11,4)
        await self.wait_for(lambda:self.s.players[2].pos['map_id']==7)
        self.assertIsNone((await b.world_request('signal_status'))['signal'])
        with self.assertRaises(ProtocolError):await b.world_request('signal_send',signal_id='bad',signal_kind='here',map_id=7,x=2,y=3)
        self.assertTrue((await b.world_request('signal_send',signal_id='guest',signal_kind='wait',map_id=7,x=10,y=11))['changed'])
        self.assertEqual((await a.world_request('signal_status'))['signal']['kind'],'wait')
        token=b.token;await b.close();await self.wait_for(lambda:self.s.players[2].writer is None)
        self.assertIsNone((await a.world_request('signal_status'))['signal'])
        b2=await self.connect('B',token)
        self.assertIsNone((await a.world_request('signal_status'))['signal'])
        self.assertIsNone((await b2.world_request('signal_status'))['signal'])
        self.assertFalse((await b2.world_request('signal_send',signal_id='guest',signal_kind='wait',map_id=7,x=10,y=11))['changed'])

    async def test_real_two_file_bridges(self):
        with tempfile.TemporaryDirectory() as d:
            x,y=Path(d)/'host',Path(d)/'guest';x.mkdir();y.mkdir()
            write_atomic(x/'signal-command.tsv','BS2SIGNAL1\tstale\tdanger\t7\t2\t3\n')
            a,b=asyncio.Event(),asyncio.Event()
            tasks=[]
            try:
                tasks.append(asyncio.create_task(run_bridge('127.0.0.1',self.port,'A',x,ready=a,resume_token_file=x/'resume-token.tsv')))
                await asyncio.wait_for(a.wait(),3)
                tasks.append(asyncio.create_task(run_bridge('127.0.0.1',self.port,'B',y,ready=b,resume_token_file=y/'resume-token.tsv')))
                await asyncio.wait_for(b.wait(),3)
                self.assertEqual((x/'signal-command.tsv').read_text(),'')
                write_atomic(x/'position.tsv','7\t2\t3\t6\n');write_atomic(y/'position.tsv','7\t10\t11\t4\n')
                await self.wait_for(lambda:self.s.players[1].pos and self.s.players[2].pos)
                write_atomic(x/'signal-command.tsv','BS2SIGNAL1\thost1\there\t7\t2\t3\n')
                await self.wait_for(lambda:'1\there\t7\t2\t3\t' in (y/'signals.tsv').read_text())
                self.assertEqual(len((x/'signals.tsv').read_text().splitlines()),1)
                self.assertNotIn('host1',(y/'signals.tsv').read_text())
                write_atomic(y/'signal-command.tsv','BS2SIGNAL1\tguest1\twait\t7\t10\t11\n')
                await self.wait_for(lambda:'2\twait\t7\t10\t11\t' in (x/'signals.tsv').read_text())
                write_atomic(y/'position.tsv','8\t10\t11\t4\n')
                await self.wait_for(lambda:len((x/'signals.tsv').read_text().splitlines())==1 and len((y/'signals.tsv').read_text().splitlines())==1)
                # Local opt-out stops receiving and sending signal IPC.
                write_atomic(y/'position.tsv','7\t10\t11\t4\n')
                await self.wait_for(lambda:self.s.players[2].pos['map_id']==7)
                write_atomic(y/'signals-off.txt','')
                await self.wait_for(lambda:(y/'signals.tsv').read_text()=='BS2SIGNAL1\toffline\t2\n')
                write_atomic(y/'signal-command.tsv','BS2SIGNAL1\tignored\tdanger\t7\t10\t11\n')
                await asyncio.sleep(.8) # one disabled poll marks command ignored
                (y/'signals-off.txt').unlink()
                await self.wait_for(lambda:(y/'signals.tsv').read_text()=='BS2SIGNAL1\tonline\t2\n')
                self.assertNotIn('ignored',self.s.map_signals.recent[2])
                self.assertEqual(self.s.map_signals.active,{})
                tasks[1].cancel();await asyncio.gather(tasks[1],return_exceptions=True)
                self.assertEqual((y/'signals.tsv').read_text(),'BS2SIGNAL1\toffline\t2\n')
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)


if __name__=='__main__':unittest.main()
