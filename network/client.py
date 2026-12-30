"""Reference client API and interactive terminal demo for the co-op protocol."""
import argparse
import asyncio
import secrets
from protocol import VERSION, MAX_FRAME, ProtocolError, receive, send, integer
from connection_errors import ConnectionFailure, join_error_code, tcp_error_code

class Client:
    def __init__(self):
        self.reader = self.writer = None
        self.id = self.token = None
        self.seq = 0
        self.snapshot = None

    async def connect(self, host, port, name, password='', resume=None, build_id=None, expected_slot=None):
        if expected_slot is not None and not integer(expected_slot,1,2):
            raise ConnectionFailure('game-role-mismatch')
        try:
            self.reader, self.writer = await asyncio.wait_for(asyncio.open_connection(host, port, limit=MAX_FRAME), 5)
        except (OSError, TimeoutError) as exc:
            raise ConnectionFailure(tcp_error_code(exc)) from None
        try:
            message = {'type':'hello', 'version':VERSION, 'name':name, 'password':password}
            if build_id is not None:message['build_id']=build_id
            if expected_slot is not None:message['expected_slot']=expected_slot
            if resume is not None:
                message['resume'] = resume
            await send(self.writer, message)
            response = await asyncio.wait_for(receive(self.reader), 5)
            if response is None:
                raise ConnectionFailure('game-disconnected')
            if response['type'] != 'welcome':
                raise ConnectionFailure(join_error_code(response))
            if (set(response) != {'type','id','resume','next_seq'} or
                not integer(response['id'],1,2) or type(response['resume']) is not str or
                not 16 <= len(response['resume']) <= 128 or
                not integer(response['next_seq'],0,2**53)):
                raise ConnectionFailure('game-response-invalid')
            if expected_slot is not None and response['id']!=expected_slot:
                raise ConnectionFailure('game-role-mismatch')
            self.id, self.token, self.seq = response['id'], response['resume'], response['next_seq']
            return response
        except ConnectionFailure:
            await self.close()
            raise
        except TimeoutError:
            await self.close()
            raise ConnectionFailure('game-handshake-timeout') from None
        except OSError:
            await self.close()
            raise ConnectionFailure('game-disconnected') from None
        except ProtocolError:
            await self.close()
            raise ConnectionFailure('game-response-invalid') from None
        except BaseException:
            await self.close()
            raise

    async def world_request(self,kind,**fields):
        # Use only when this client owns its reader (no concurrent next_message).
        req=secrets.token_hex(8)
        await send(self.writer,dict(fields,type=kind,request_id=req))
        while True:
            msg=await asyncio.wait_for(self.next_message(),5)
            if msg.get('request_id')==req:
                if msg['type']=='command_error':raise ProtocolError(msg['reason'])
                return msg

    async def fetch_progress(self):
        # Buffer entire snapshot, never expose a half-applied revision.
        for _ in range(5):
            info=await self.world_request('world_info')
            rev=info['revision'];cursor=0;values={}
            try:
                while cursor is not None:
                    page=await self.world_request('world_page',revision=rev,cursor=cursor)
                    values.update(page['entries'])
                    cursor=page['next_cursor']
                return rev,values
            except ProtocolError as exc:
                if 'page revision changed' not in str(exc):raise
        raise ProtocolError('world changed too frequently; retry later')

    async def move(self, map_id, x, y, direction):
        await send(self.writer, {'type':'position', 'map_id':map_id, 'x':x, 'y':y,
                                'direction':direction, 'seq':self.seq})
        self.seq += 1

    async def set_flag(self,key,value,expected_revision):
        await send(self.writer,{'type':'progress_set','key':key,'value':value,'expected_revision':expected_revision})

    async def start_battle(self):
        await send(self.writer,{'type':'battle_start','encounter':'prototype.training'})

    async def battle_action(self,battle_id,turn,action):
        await send(self.writer,{'type':'battle_action','battle_id':battle_id,'turn':turn,'action':action})

    async def ping(self):
        """Keep an idle session alive; the existing reader receives its pong."""
        await send(self.writer,{'type':'ping'})

    async def next_message(self):
        # Only the authenticated server stream may use the snapshot budget.
        msg = await receive(self.reader,allow_snapshot=True)
        if msg is None:
            raise EOFError('server disconnected')
        if msg['type'] == 'snapshot':
            self.snapshot = msg
        return msg

    def visible_peers(self, map_id):
        if self.snapshot is None:
            return []
        return [p for p in self.snapshot['players'] if p['id'] != self.id and p['online']
                and p.get('position_ready') is not False and p['position'] is not None and p['position']['map_id'] == map_id]

    async def close(self):
        if self.writer:
            self.writer.close()
            try:
                await self.writer.wait_closed()
            except OSError:
                pass
            self.writer = None

async def demo(args):
    c = Client()
    await c.connect(args.host, args.port, args.name, args.password, args.resume)
    print('Player:', c.id, '\nResume token (keep private):', c.token, flush=True)
    print('Commands: MAP X Y DIRECTION | flag KEY true/false | battle | attack | guard | quit',flush=True)
    async def display():
        while True:
            msg = await c.next_message()
            if msg['type']!='pong':print('\n', msg, flush=True)
    async def heartbeat():
        while True:
            await c.ping()
            await asyncio.sleep(2)
    task = asyncio.create_task(display())
    pulse = asyncio.create_task(heartbeat())
    try:
        while not task.done():
            line = await asyncio.to_thread(input, '> ')
            if line.strip().lower() == 'quit':
                break
            try:
                parts=line.strip().split()
                if parts==['battle']:
                    await c.start_battle()
                elif len(parts)==1 and parts[0] in ('attack','guard'):
                    battle=(c.snapshot or {}).get('battle')
                    if battle is None:print('No battle yet.');continue
                    await c.battle_action(battle['id'],battle['turn'],parts[0])
                elif len(parts)==3 and parts[0]=='flag' and parts[2] in ('true','false'):
                    world=(c.snapshot or {}).get('world')
                    if world is None:print('No world received yet.');continue
                    await c.set_flag(parts[1],parts[2]=='true',world['revision'])
                else:
                    m,x,y,d=map(int,parts);await c.move(m,x,y,d)
            except ValueError:
                print('Invalid command.')
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        task.cancel();pulse.cancel()
        await asyncio.gather(task,pulse,return_exceptions=True)
        await c.close()

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host', default='127.0.0.1')
    p.add_argument('--port', type=int, default=38765)
    p.add_argument('--name', required=True)
    p.add_argument('--password', default='')
    p.add_argument('--resume')
    try:
        asyncio.run(demo(p.parse_args()))
    except (OSError, ProtocolError, asyncio.TimeoutError) as exc:
        raise SystemExit(str(exc))
