import asyncio
import tempfile
import unittest
from pathlib import Path
from client import Client
from protocol import MAX_FRAME, send
from server import Session
from gameplay import World, CommandError, ENCOUNTER

class GameplayTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'progress.json'
        self.clients=[]
        await self.start()

    async def start(self):
        self.session=Session('pw',self.path)
        self.server=await asyncio.start_server(self.session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        self.port=self.server.sockets[0].getsockname()[1]

    async def shutdown(self):
        for c in self.clients:await c.close()
        self.clients=[]
        self.server.close();await self.server.wait_closed();await self.session.close()

    async def asyncTearDown(self):
        await self.shutdown();self.temp.cleanup()

    async def connect(self,name,resume=None):
        c=Client();self.clients.append(c)
        await c.connect('127.0.0.1',self.port,name,'pw',resume)
        return c

    async def until(self,c,check):
        async def loop():
            while True:
                m=await c.next_message()
                if check(m):return m
        return await asyncio.wait_for(loop(),10) # durable disk commits may take several seconds on Windows

    async def snapshot(self,c,check):
        return await self.until(c,lambda m:m['type']=='snapshot' and check(m))

    async def error(self,c,text):
        m=await self.until(c,lambda m:m['type']=='command_error')
        self.assertIn(text,m['reason'])

    async def pair(self,same=True):
        a,b=await self.connect('Host'),await self.connect('Guest')
        await a.move(1,2,3,6);await b.move(1 if same else 2,3,4,4)
        for c in (a,b):
            await self.snapshot(c,lambda m:len(m['players'])==2 and all(p['position'] for p in m['players']))
        return a,b

    async def start_battle(self,a,b):
        await a.start_battle()
        for c in (a,b):
            m=await self.snapshot(c,lambda m:m['battle'] and m['battle']['status']=='active')
        return m['battle']['id']

    async def round(self,a,b,bid,turn,first='attack',second='attack'):
        await a.battle_action(bid,turn,first)
        await b.battle_action(bid,turn,second)
        results=[]
        for c in (a,b):
            s=await self.snapshot(c,lambda m:m['battle'] and (m['battle']['turn']>turn or m['battle']['status']!='active'))
            results.append(s)
        self.assertEqual(results[0]['battle'],results[1]['battle'])
        self.assertEqual(results[0]['world'],results[1]['world'])
        return results[0]

    async def test_host_only_shared_progress_and_persistence(self):
        a,b=await self.pair()
        await b.set_flag('door.open',True,0);await self.error(b,'only host')
        await a.set_flag('door.open',True,0)
        for c in (a,b):
            await self.snapshot(c,lambda m:m['world']['flags'].get('door.open') is True)
        await a.set_flag('door.open',False,0);await self.error(a,'stale world')
        self.assertEqual(World(self.path).state['revision'],1)
        await self.shutdown();await self.start()
        a,b=await self.pair()
        for c in (a,b):
            self.assertEqual(c.snapshot['world']['revision'],1)
            self.assertTrue(c.snapshot['world']['flags']['door.open'])

    async def test_battle_waits_and_victory_committed_once(self):
        a,b=await self.pair();bid=await self.start_battle(a,b)
        await a.battle_action(bid,1,'attack')
        s=await self.snapshot(b,lambda m:m['battle'] and m['battle']['players'][0]['ready'])
        self.assertEqual(s['battle']['enemy_hp'],36)
        await a.battle_action(bid,1,'guard');await self.error(a,'already locked')
        await b.battle_action(bid,1,'attack')
        for c in (a,b):
            s=await self.snapshot(c,lambda m:m['battle'] and m['battle']['turn']==2)
            self.assertEqual(s['battle']['enemy_hp'],12)
        await a.battle_action(bid,1,'attack');await self.error(a,'stale')
        result=await self.round(a,b,bid,2)
        self.assertEqual(result['battle']['status'],'won')
        self.assertEqual(result['world']['completed'],[ENCOUNTER])
        self.assertEqual(World(self.path).state['revision'],1)
        await a.start_battle();await self.error(a,'already completed')
        await a.battle_action(bid,2,'attack');await self.error(a,'stale')
        self.assertEqual(World(self.path).state['revision'],1)
        await self.shutdown();await self.start();a,b=await self.pair()
        await a.start_battle();await self.error(a,'already completed')

    async def test_battle_pauses_on_disconnect_and_resumes(self):
        a,b=await self.pair();bid=await self.start_battle(a,b)
        await a.battle_action(bid,1,'attack')
        await self.snapshot(b,lambda m:m['battle']['players'][0]['ready'])
        token=b.token;await b.close()
        await self.snapshot(a,lambda m:m['battle']['paused'])
        await a.battle_action(bid,1,'attack');await self.error(a,'paused')
        b=await self.connect('Guest',token)
        for c in (a,b):await self.snapshot(c,lambda m:m['battle'] and not m['battle']['paused'])
        await b.battle_action(bid,1,'guard')
        for c in (a,b):
            s=await self.snapshot(c,lambda m:m['battle']['turn']==2)
            self.assertEqual(s['battle']['enemy_hp'],24)
            self.assertEqual([p['hp'] for p in s['battle']['players']],[22,28])

    async def test_validation_same_map_authority_and_movement_lock(self):
        a,b=await self.pair(same=False)
        await b.start_battle();await self.error(b,'only host')
        await a.start_battle();await self.error(a,'same map')
        await b.move(1,3,4,4)
        await self.snapshot(a,lambda m:m['players'][1]['position']['map_id']==1)
        bid=await self.start_battle(a,b)
        await a.move(2,0,0,2);await self.error(a,'movement locked')
        await a.set_flag('blocked',True,0);await self.error(a,'locked during battle')
        await send(a.writer,{'type':'battle_action','battle_id':bid,'turn':1,'action':'attack','id':2})
        s=await self.snapshot(b,lambda m:m['battle']['players'][0]['ready'])
        self.assertFalse(s['battle']['players'][1]['ready'])

    async def test_defeat_does_not_unlock_encounter(self):
        a,b=await self.pair();bid=await self.start_battle(a,b)
        # Guard forever; placeholder enemy chip damage defeats both on turn 15.
        for turn in range(1,16):
            result=await self.round(a,b,bid,turn,'guard','guard')
        self.assertEqual(result['battle']['status'],'lost')
        self.assertEqual(result['world']['completed'],[])
        self.assertFalse(self.path.exists())
        second=await self.start_battle(a,b)
        self.assertNotEqual(second,bid)

    async def test_failed_disk_commit_preserves_state_and_battle_can_retry(self):
        a,b=await self.pair();bid=await self.start_battle(a,b)
        await self.round(a,b,bid,1)
        self.session.world.path=Path(self.temp.name)/'missing'/'save.json'
        await a.battle_action(bid,2,'attack')
        await self.snapshot(b,lambda m:m['battle']['players'][0]['ready'])
        await b.battle_action(bid,2,'attack');await self.error(b,'save failed')
        self.assertEqual(self.session.battle.status,'active')
        self.assertEqual(self.session.world.state['revision'],0)
        self.session.world.path=self.path
        await b.battle_action(bid,2,'attack')
        await self.snapshot(a,lambda m:m['battle']['status']=='won')
        self.assertEqual(World(self.path).state['completed'],[ENCOUNTER])

class SaveTests(unittest.TestCase):
    def test_corrupt_save_rejected_and_original_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'bad.json';path.write_bytes(b'broken!')
            with self.assertRaisesRegex(CommandError,'original left unchanged'):World(path)
            self.assertEqual(path.read_bytes(),b'broken!')

    def test_duplicate_flags_dont_increment_revision(self):
        w=World();self.assertTrue(w.set_flag('test',True,0))
        self.assertFalse(w.set_flag('test',True,1));self.assertEqual(w.state['revision'],1)
        with self.assertRaises(CommandError):w.set_flag('test',False,0)

if __name__=='__main__':unittest.main()
