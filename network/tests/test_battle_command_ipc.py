import asyncio
import tempfile
import unittest
from pathlib import Path
from battle_command_ipc import parse_battle_command
from bridge import run_bridge,write_atomic
from protocol import MAX_FRAME
from server import Session

class GrammarTest(unittest.TestCase):
    def test_commands(self):
        self.assertEqual(parse_battle_command('battle_input_open',['1','7','skill:1:0,1;item:2:-1']),{'input_id':1,'actor':7,'options':[['skill',1,[0,1]],['item',2,[-1]]]})
        self.assertEqual(parse_battle_command('battle_input_choose',['1','skill','1','-1'])['target'],-1)
        self.assertEqual(parse_battle_command('battle_observe',['2','action','enemy','3','54'])['subject'],3)
        self.assertEqual(parse_battle_command('battle_input_finish',['1','false'])['accepted'],False)
    def test_malformed_commands(self):
        for kind,args in [('battle_input_open',['1','7','skill:1:']),('battle_input_choose',['1','unknown','1','0']),('battle_observe',['NaN','start','1']),('battle_input_finish',['1','yes']),('battle_input_open',['1','7','skill:1:0;'] )]:
            self.assertIsNone(parse_battle_command(kind,args))

class FileBridgeBattleInputTest(unittest.IsolatedAsyncioTestCase):
    async def test_complete_real_tcp_file_handshake(self):
        session=Session()
        server=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=server.sockets[0].getsockname()[1]
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);a=base/'a';b=base/'b';a.mkdir();b.mkdir()
            ra=asyncio.Event();rb=asyncio.Event()
            ta=asyncio.create_task(run_bridge('127.0.0.1',port,'Host',a,ready=ra))
            tb=None
            async def wait(path,text):
                async def poll():
                    while True:
                        try:
                            if text in path.read_text(encoding='ascii'): return
                        except OSError:pass
                        await asyncio.sleep(.03)
                await asyncio.wait_for(poll(),3)
            async def command(folder,row,req):
                write_atomic(folder/'command.tsv',row+'\n')
                await wait(folder/'receipt.tsv',req+'\tchanged')
            try:
                await asyncio.wait_for(ra.wait(),2)
                tb=asyncio.create_task(run_bridge('127.0.0.1',port,'Guest',b,ready=rb))
                await asyncio.wait_for(rb.wait(),2)
                await command(a,'obs01\tbattle_observe\t1\tstart\t3','obs01')
                await wait(b/'battle-observation.tsv','\t1\tactive\t3')
                await command(a,'open01\tbattle_input_open\t1\t7\tskill:1:0,1;item:2:-1','open01')
                await wait(b/'battle-input.tsv','O\tskill\t1\t0,1')
                write_atomic(b/'command.tsv','bad01\tbattle_input_choose\t1\tskill\t1\t9\n')
                await wait(b/'receipt.tsv','bad01\trejected')
                await command(b,'pick01\tbattle_input_choose\t1\tskill\t1\t1','pick01')
                await wait(a/'battle-input.tsv','S\tskill\t1\t1')
                await command(a,'done01\tbattle_input_finish\t1\ttrue','done01')
                await wait(b/'battle-input.tsv','\t0\t0\tidle\t0')
                await command(a,'obs02\tbattle_observe\t2\taction\tactor\t7\t1','obs02')
                await command(a,'obs03\tbattle_observe\t3\tend\t0','obs03')
                await wait(b/'battle-observation.tsv','\t3\tended\t3\t0\t0')
                self.assertEqual(session.world.state['completed'],[])
            finally:
                tasks=[ta]+([tb] if tb is not None else [])
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                server.close();await server.wait_closed();await session.close()

if __name__=='__main__':unittest.main()
