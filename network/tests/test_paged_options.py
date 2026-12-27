import asyncio,tempfile,unittest,json
from pathlib import Path
from bridge import run_bridge,write_atomic,read_command
from battle_input_queue import MAX_OPTIONS,MAX_TARGETS,PREVIEW_OPTIONS
from protocol import MAX_FRAME
from server import Session
class PagedOptionsTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_publish_all_64_and_select_last(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'a';b=root/'b';a.mkdir();b.mkdir()
            s=Session()
            listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1];tasks=[]
            async def wait(path,needle):
                async def poll():
                    while not path.exists() or needle not in path.read_text(encoding='ascii'):await asyncio.sleep(.05)
                    return path.read_text(encoding='ascii')
                return await asyncio.wait_for(poll(),5)
            try:
                for name,folder in [('host',a),('guest',b)]:
                    ready=asyncio.Event()
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready)))
                    await asyncio.wait_for(ready.wait(),3)
                write_atomic(a/'command.tsv','s1\tbattle_observe\t1\tstart\t1\n')
                await wait(a/'receipt.tsv','s1\tchanged')
                opts=[['skill',999999-i,list(range(56,56+MAX_TARGETS))] for i in range(MAX_OPTIONS)]
                encoded=';'.join(f'{k}:{i}:'+','.join(map(str,t)) for k,i,t in opts)
                write_atomic(a/'command.tsv',f'o1\tbattle_input_open\t1\t201\t{encoded}\n')
                msg=read_command(a/'command.tsv')
                self.assertEqual(len(msg['options']),MAX_OPTIONS)
                self.assertLess(len(json.dumps(msg,separators=(',',':')).encode())+1,MAX_FRAME)
                await wait(a/'receipt.tsv','o1\tchanged')
                out=await wait(b/'battle-input.tsv',f'O\tskill\t{opts[-1][1]}\t')
                self.assertEqual(sum(r.startswith('O\t') for r in out.splitlines()),MAX_OPTIONS)
                self.assertLess(len(out.encode()),4096)
                self.assertEqual(len(s.snapshot()['battle_input']['options']),PREVIEW_OPTIONS)
                write_atomic(b/'command.tsv',f'c1\tbattle_input_choose\t1\tskill\t{opts[-1][1]}\t63\n')
                await wait(b/'receipt.tsv','c1\tchanged')
                await wait(a/'battle-input.tsv',f'S\tskill\t{opts[-1][1]}\t63')
                self.assertEqual(s.battle_input.pending['choice'],['skill',opts[-1][1],63])
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
