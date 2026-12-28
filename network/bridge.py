"""Local file bridge for an RGSS3 client that cannot use Python sockets in-game.

The engine adapter writes position.tsv. The bridge publishes peers.tsv.
No game files are changed by this program.
"""
import argparse
import asyncio
import os
import time
import json
import re
from pathlib import Path
from client import Client
from protocol import ProtocolError, position, send
from world_state_ipc import encode_world
from battle_observation import encode_observation
from battle_input_queue import encode_input
from battle_command_ipc import parse_battle_command
from battle_stats import encode_stats
from avatar_profile import read_avatar,encode_avatars
from progress_ipc import encode_progress,read_patch
from event_ipc import read_report,read_batch,read_event_command,encode_event_status
from guest_bag_ipc import read_bag_command,encode_bag
from guest_character_ipc import read_character_command,encode_character,read_equip_command
from dialogue_ipc import read_report as read_dialogue,encode_status as encode_dialogue,read_cursor,read_decision
import secrets
from solo_ipc import read_solo_command,encode_solo

POLL = 0.1

def write_atomic(path, content):
    # Unique temp file per process; each session needs its own directory.
    tmp = path.with_name(path.name + f'.{os.getpid()}.tmp')
    tmp.write_text(content, encoding='ascii', newline='\n')
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(.01)

def read_position(path):
    try:
        with path.open('rb') as f:
            raw = f.read(129)
        if len(raw)>128 or not raw.endswith(b'\n'):
            return None
        m,x,y,d=map(int,raw.decode('ascii').strip().split('\t'))
        position(dict(map_id=m,x=x,y=y,direction=d,seq=0))
        return m,x,y,d
    except (OSError, UnicodeError, ValueError):
        return None

def publish(path, client, status):
    snap=client.snapshot or {'revision':-1,'players':[]}
    out=['\t'.join(map(str,('BS2COOP1',status,client.id or 0,snap['revision'])))]
    if status=='online':
        for p in snap['players']:
            pos=p['position']
            if p['id'] != client.id and p['online'] and pos is not None:
                out.append('\t'.join(map(str,(p['id'],pos['map_id'],pos['x'],pos['y'],pos['direction'],pos['seq']))))
    write_atomic(path,'\n'.join(out)+'\n')

def read_command(path):
    try:
        with path.open('rb') as f:raw=f.read(4097)
        if len(raw)>4096 or not raw.endswith(b'\n'):return None
        req,kind,*args=raw.decode('ascii').strip().split('\t')
        if not re.fullmatch(r'[a-zA-Z0-9]{1,32}',req):return None
        msg={'type':kind,'request_id':req}
        if kind=='progress_set' and len(args)==3 and args[1] in ('true','false'):
            msg.update(key=args[0],value=args[1]=='true',expected_revision=int(args[2]))
        elif kind=='battle_start' and not args:
            msg['encounter']='prototype.training'
        elif kind=='battle_action' and len(args)==3 and args[2] in ('attack','guard'):
            msg.update(battle_id=args[0],turn=int(args[1]),action=args[2])
        else:
            battle=parse_battle_command(kind,args)
            if battle is None:return None
            msg.update(battle)
        return msg
    except (OSError,UnicodeError,ValueError):return None

def publish_gameplay(path,client,status):
    snap=client.snapshot or {'world':None,'battle':None,'revision':-1}
    # Machine-readable JSON; no requirement for the Ruby runtime to parse it yet.
    data={'status':status,'player_id':client.id or 0,'revision':snap['revision'],
          'world':snap['world'],'battle':snap['battle']}
    write_atomic(path,json.dumps(data,ensure_ascii=True,separators=(',',':'))+'\n')
    write_atomic(path.with_name('world.tsv'),encode_world(snap,status,client.id or 0))
    write_atomic(path.with_name('battle-observation.tsv'),encode_observation(snap,status,client.id or 0))
    input_snap=snap
    p=snap.get('battle_input')
    if client.id==2 and p and p.get('option_count',len(p['options']))>len(p['options']):
        cache=getattr(client,'input_options_cache',None)
        if cache and cache[0]==p['id'] and len(cache[1])==p['option_count']:
            input_snap=dict(snap,battle_input=dict(p,options=cache[1]))
        else:
            # Do not let the native window show an incomplete skill list.
            input_snap=dict(snap,battle_input=None)
    write_atomic(path.with_name('battle-input.tsv'),encode_input(input_snap,status,client.id or 0))
    observation=snap.get('battle_observation') or {}
    write_atomic(path.with_name('battle-stats.tsv'),encode_stats(observation.get('stats'),status,client.id or 0,observation.get('seq',0)))
    write_atomic(path.with_name('avatars.tsv'),encode_avatars(snap,status,client.id or 0))

def publish_receipt(path,msg):
    req=msg['request_id']
    if msg['type']=='command_result':status='changed' if msg['changed'] else 'unchanged'
    else:status='rejected'
    reason=msg.get('reason','').replace('\t',' ').replace('\n',' ')
    write_atomic(path,f'{req}\t{status}\t{reason}\n')

async def run_bridge(host, port, name, folder, password='', resume=None, ready=None, progress_enabled=False,event_enabled=False,checkpoint_repo=None,build_id=None,resume_token_file=None,bag_enabled=False,dialogue_enabled=False,character_enabled=False,solo_enabled=False):
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    c=Client()
    incoming=folder/'position.tsv'
    avatar_file=folder/'avatar.tsv'
    outgoing=folder/'peers.tsv'
    game_state=folder/'gameplay.json'
    command_file=folder/'command.tsv'
    receipt=folder/'receipt.tsv'
    publish(outgoing,c,'connecting')
    publish_gameplay(game_state,c,'connecting')
    # Ignore a command left from an earlier bridge process.
    old=read_command(command_file)
    last_request=old['request_id'] if old else None
    pending=None
    tasks=[]
    progress_file=folder/'progress.tsv'
    patch_file=folder/'progress-patch.tsv'
    progress_receipt=folder/'progress-receipt.tsv'
    progress_pending={}
    initial_patch=read_patch(patch_file) if progress_enabled else None
    last_patch=(initial_patch or {}).get('request_id')
    if progress_enabled:
        write_atomic(progress_file,encode_progress('connecting',0,-1,{}))
    event_file=folder/'event-status.tsv'
    report_file=folder/'event-report.tsv'
    event_command=folder/'event-command.tsv'
    event_receipt=folder/'event-receipt.tsv'
    initial_event=read_event_command(event_command) if event_enabled else None
    last_event=(initial_event or {}).get('request_id')
    if event_enabled:write_atomic(event_file,encode_event_status('connecting',0))
    checkpoint_seen=set()
    if checkpoint_repo is not None:
        checkpoint_seen={p.stem for p in checkpoint_repo.root.glob('coop-*.tsv')}
    async def checkpoint_loop():
        if c.id!=1:return
        while True:
            for meta in sorted(checkpoint_repo.root.glob('coop-*.tsv')):
                gen=meta.stem
                if gen in checkpoint_seen:continue
                checkpoint_seen.add(gen)
                try:
                    await asyncio.to_thread(checkpoint_repo.commit,gen)
                    write_atomic(folder/'checkpoint-result.tsv',f'{gen}\tcommitted\n')
                except (ValueError,OSError) as exc:
                    reason=str(exc).replace('\t',' ').replace('\n',' ')
                    write_atomic(folder/'checkpoint-result.tsv',f'{gen}\trejected\t{reason}\n')
            await asyncio.sleep(.5)
    bag_state_file=folder/'guest-bag-state.tsv'
    bag_offer_file=folder/'guest-bag-offer.tsv'
    bag_update_file=folder/'guest-bag-update.tsv'
    bag_receipt=folder/'guest-bag-receipt.tsv'
    last_bag_request=None
    if bag_enabled:
        older_offer=read_bag_command(bag_offer_file,False)
        older_update=read_bag_command(bag_update_file,True)
        older_bag_requests={v['request_id'] for v in (older_offer,older_update) if v}
        write_atomic(bag_state_file,encode_bag('connecting',0))
    else:older_bag_requests=set()
    dialogue_out=folder/'dialogue-out.tsv'
    dialogue_in=folder/'dialogue-in.tsv'
    dialogue_cursor=folder/'dialogue-cursor.tsv'
    dialogue_epoch=secrets.token_hex(8) if dialogue_enabled else None
    if dialogue_enabled:
        write_atomic(dialogue_in,encode_dialogue('connecting',0))
        write_atomic(folder/'dialogue-session.tsv',dialogue_epoch+'\n')
    def dialogue_decisions():
        if not dialogue_epoch:return []
        prefix=f'dialogue-decision-{dialogue_epoch}-'
        rows=[]
        for path in folder.glob(prefix+'*.tsv'):
            seq=path.name[len(prefix):-4]
            if seq.isascii() and seq.isdecimal() and 1<=len(seq)<=16 and 1<=int(seq)<=2**53-1:
                rows.append((int(seq),path))
        return sorted(rows,key=lambda row:row[0])
    character_file=folder/'guest-character-state.tsv'
    character_offer=folder/'guest-character-offer.tsv'
    character_update=folder/'guest-character-update.tsv'
    character_receipt=folder/'guest-character-receipt.tsv'
    equip_cmd=folder/'guest-equip-command.tsv'
    equip_receipt=folder/'guest-equip-receipt.tsv'
    older_character=set()
    if character_enabled:
        older_character={v['request_id'] for v in (read_character_command(character_offer,False),read_character_command(character_update,True)) if v}
        write_atomic(character_file,encode_character('connecting',0))
    solo_file=folder/'solo-status.tsv';solo_command=folder/'solo-command.tsv';solo_receipt=folder/'solo-receipt.tsv';solo_context=folder/'solo-context.tsv'
    initial_solo=read_solo_command(solo_command) if solo_enabled else None
    if solo_enabled:
        write_atomic(solo_file,encode_solo('connecting',0));write_atomic(solo_context,'')
    async def solo_loop():
        last=(initial_solo or {}).get('request_id');last_tier=None
        while True:
            if c.id==1:
                try:
                    with solo_context.open('rb') as f:raw=f.read(8)
                    if raw in (b'0\n',b'1\n',b'2\n',b'0\r\n',b'1\r\n',b'2\r\n'):
                        tier=int(raw)
                        if tier!=last_tier:
                            await progress_request('solo_context',tier=tier);last_tier=tier
                except (OSError,ProtocolError):pass
            cmd=read_solo_command(solo_command)
            if cmd and cmd['request_id']!=last:
                last=cmd.pop('request_id');kind=cmd.pop('type')
                try:
                    response=await progress_request(kind,**cmd);response['request_id']=last
                except ProtocolError as exc:
                    response={'type':'command_error','request_id':last,'reason':str(exc)}
                publish_receipt(solo_receipt,response)
            status=await progress_request('solo_status')
            write_atomic(solo_file,encode_solo('online',c.id,status))
            await asyncio.sleep(.15)
    async def progress_request(request_type,**fields):
        req=secrets.token_hex(16)
        fut=asyncio.get_running_loop().create_future()
        progress_pending[req]=fut
        try:
            await send(c.writer,dict(fields,type=request_type,request_id=req))
            response=await asyncio.wait_for(fut,5)
            if response['type']=='command_error':raise ProtocolError(response['reason'])
            return response
        finally:
            progress_pending.pop(req,None)
    async def dialogue_loop():
        last=0;last_cursor=None
        async def send_cursor(cursor):
            nonlocal last_cursor
            try:await progress_request('dialogue_cursor',**cursor)
            except ProtocolError:
                pass
            last_cursor=cursor
        async def send_report(report):
            nonlocal last
            try:
                await progress_request('dialogue_report',**report)
                last=report['seq'];return True
            except ProtocolError as exc:
                if 'different map' in str(exc):return None
                last=report['seq'];return False
        while True:
            if c.id==1:
                # Read live report before scanning decision files. The engine
                # atomically publishes OK before replacing the live report;
                # a newer snapshot cannot overtake an earlier committed OK.
                report=read_dialogue(dialogue_out)
                decisions=dialogue_decisions()
                handled=False
                for seq,path in decisions[:64]:
                    decision=read_decision(path)
                    if not decision or decision['report']['seq']!=seq or seq<last:
                        path.unlink(missing_ok=True);continue
                    accepted=True
                    if seq>last:accepted=await send_report(decision['report'])
                    if accepted is None:
                        if report and report['seq']>seq and report['map_id']!=decision['report']['map_id']:
                            path.unlink(missing_ok=True);continue
                        handled=True;break
                    if accepted:
                        await send_cursor(decision['cursor'])
                    path.unlink(missing_ok=True)
                    # Keep each accepted decision visible for at least one
                    # poll; recent server history protects older displayed UI.
                    handled=True;break
                if not handled:
                    cursor=read_cursor(dialogue_cursor)
                    if cursor and cursor!=last_cursor and cursor['seq']<=last:
                        await send_cursor(cursor)
                    if report and report['seq']>last:
                        await send_report(report)
                    if cursor and cursor!=last_cursor and cursor['seq']==last:
                        await send_cursor(cursor)
            status=await progress_request('dialogue_status')
            write_atomic(dialogue_in,encode_dialogue('online',c.id,status))
            await asyncio.sleep(.12)
    async def bag_loop():
        nonlocal last_bag_request
        cached=None
        async def fetch():
            nonlocal cached
            fields={'known_revision':cached['revision']} if cached is not None else {}
            result=await progress_request('guest_bag_status',**fields)
            if result.get('unchanged') is True:
                if cached is None or cached['revision']!=result['revision']:
                    raise ProtocolError('bag revision hint mismatch')
            else:cached=result
            return cached
        while True:
            status=await fetch()
            is_host=c.id==1
            cmd=read_bag_command(bag_update_file if is_host else bag_offer_file,is_host)
            if cmd and cmd['request_id']!=last_bag_request and cmd['request_id'] not in older_bag_requests:
                last_bag_request=cmd.pop('request_id')
                kind=cmd.pop('type')
                try:
                    if kind=='guest_bag_offer' and status['bag'] is not None:
                        # Rejoining guests never replace the authoritative bag.
                        raise ProtocolError('guest bag already initialized')
                    result=await progress_request(kind,**cmd)
                    result['request_id']=last_bag_request
                except ProtocolError as exc:
                    result={'type':'command_error','request_id':last_bag_request,'reason':str(exc)}
                publish_receipt(bag_receipt,result)
                status=await fetch()
            write_atomic(bag_state_file,encode_bag('online',c.id,status))
            await asyncio.sleep(.4)
    async def character_loop():
        last=None;initial_equip=read_equip_command(equip_cmd)
        last_equip=initial_equip['request_id'] if initial_equip else None
        while True:
            status=await progress_request('guest_character_status')
            is_host=c.id==1
            cmd=read_character_command(character_update if is_host else character_offer,is_host)
            if cmd and cmd['request_id']!=last and cmd['request_id'] not in older_character:
                last=cmd.pop('request_id')
                kind=cmd.pop('type')
                try:
                    if kind=='guest_character_offer' and status['character'] is not None:
                        raise ProtocolError('character already initialized')
                    result=await progress_request(kind,**cmd)
                    result['request_id']=last
                except ProtocolError as exc:
                    result={'type':'command_error','request_id':last,'reason':str(exc)}
                publish_receipt(character_receipt,result)
                status=await progress_request('guest_character_status')
            ec=read_equip_command(equip_cmd)
            if ec and ec['request_id']!=last_equip:
                last_equip=ec.pop('request_id')
                kind=ec.pop('type')
                try:
                    result=await progress_request(kind,**ec)
                    result['request_id']=last_equip
                except ProtocolError as exc:
                    result={'type':'command_error','request_id':last_equip,'reason':str(exc)}
                publish_receipt(equip_receipt,result)
                status=await progress_request('guest_character_status')
            write_atomic(character_file,encode_character('online',c.id,status))
            await asyncio.sleep(.35)
    async def battle_option_loop():
        while True:
            p=(c.snapshot or {}).get('battle_input')
            if c.id==2 and p and p.get('option_count',len(p['options']))>len(p['options']):
                cache=getattr(c,'input_options_cache',None)
                if not cache or cache[0]!=p['id']:
                    rid=p['id'];options=[];cursor=0
                    try:
                        while cursor is not None:
                            page=await progress_request('battle_options',input_id=rid,cursor=cursor)
                            options.extend(page['options'])
                            cursor=page['next_cursor']
                        current=(c.snapshot or {}).get('battle_input')
                        if current and current['id']==rid and len(options)==current['option_count']:
                            c.input_options_cache=(rid,options)
                            publish_gameplay(game_state,c,'online')
                    except ProtocolError as exc:
                        if 'input request changed' not in str(exc):raise
            else:
                c.input_options_cache=None
            await asyncio.sleep(.1)
    async def progress_loop():
        nonlocal last_patch
        revision=-1;values={}
        while True:
            if c.id==1:
                patch=read_patch(patch_file)
                if patch and patch['request_id']!=last_patch:
                    last_patch=patch['request_id']
                    try:
                        response=await progress_request('world_patch',expected_revision=patch['expected_revision'],entries=patch['entries'])
                        response['request_id']=last_patch
                    except ProtocolError as exc:
                        response={'type':'command_error','request_id':last_patch,'reason':str(exc)}
                    publish_receipt(progress_receipt,response)
            info=await progress_request('world_info')
            if info['revision']!=revision:
                new={};cursor=0
                try:
                    while cursor is not None:
                        page=await progress_request('world_page',revision=info['revision'],cursor=cursor)
                        new.update(page['entries'])
                        cursor=page['next_cursor']
                except ProtocolError as exc:
                    if 'page revision changed' not in str(exc):raise
                    await asyncio.sleep(.2)
                    continue
                revision,values=info['revision'],new
            write_atomic(progress_file,encode_progress('online',c.id,revision,values))
            await asyncio.sleep(.5)
    async def event_loop():
        nonlocal last_event
        last_report=None;sent=0.0
        while True:
            if c.id==1:
                batch=read_batch(report_file)
                row=batch if batch is not None else read_report(report_file)
                if row is not None and (row!=last_report or time.monotonic()-sent>1.5):
                    try:await progress_request('event_report_batch' if batch is not None else 'event_report',**row)
                    except ProtocolError:pass
                    last_report=row;sent=time.monotonic()
            cmd=read_event_command(event_command)
            if cmd and cmd['request_id']!=last_event:
                last_event=cmd.pop('request_id')
                kind=cmd.pop('type')
                try:
                    response=await progress_request(kind,**cmd)
                    response['request_id']=last_event
                except ProtocolError as exc:
                    response={'type':'command_error','request_id':last_event,'reason':str(exc)}
                publish_receipt(event_receipt,response)
            data=await progress_request('event_status')
            write_atomic(event_file,encode_event_status('online',c.id,data))
            await asyncio.sleep(.2)
    try:
        await c.connect(host,port,name,password,resume,build_id)
        if resume_token_file is not None:
            write_atomic(Path(resume_token_file),c.token+'\n')
            print(f'Connected as player {c.id}; reconnect token stored locally.',flush=True)
        else:
            print(f'Connected as player {c.id}; resume token (keep private): {c.token}',flush=True)
        if ready is not None:
            ready.set()
        async def from_game():
            nonlocal last_request,pending
            last=None
            last_avatar=None
            was_in_battle=False
            last_heartbeat=0.0
            while True:
                if c.snapshot is not None and time.monotonic()-last_heartbeat >= .5:
                    publish(outgoing,c,'online')
                    publish_gameplay(game_state,c,'online')
                    last_heartbeat=time.monotonic()
                b=(c.snapshot or {}).get('battle')
                in_battle=bool(b and b['status']=='active')
                if was_in_battle and not in_battle:last=None
                was_in_battle=in_battle
                p=read_position(incoming)
                if not in_battle and p is not None and p!=last:
                    await c.move(*p)
                    last=p
                avatar=read_avatar(avatar_file)
                if avatar is not None and avatar!=last_avatar:
                    await send(c.writer,{'type':'avatar','profile':avatar})
                    last_avatar=avatar
                cmd=read_command(command_file)
                if pending is None and cmd and cmd['request_id']!=last_request:
                    pending=last_request=cmd['request_id']
                    await send(c.writer,cmd)
                await asyncio.sleep(POLL)
        async def to_game():
            nonlocal pending
            while True:
                msg=await c.next_message()
                if msg.get('request_id') in progress_pending:
                    f=progress_pending[msg['request_id']]
                    if not f.done():f.set_result(msg)
                    continue
                if msg['type']=='snapshot':
                    publish(outgoing,c,'online')
                    publish_gameplay(game_state,c,'online')
                elif msg['type'] in ('command_result','command_error') and msg.get('request_id') is not None:
                    if msg['request_id']==pending:
                        publish_receipt(receipt,msg)
                        pending=None
                elif msg['type']=='error':
                    raise ProtocolError(msg['reason'])
        tasks=[asyncio.create_task(from_game()),asyncio.create_task(to_game())]
        if c.id==2:tasks.append(asyncio.create_task(battle_option_loop()))
        if progress_enabled:tasks.append(asyncio.create_task(progress_loop()))
        if event_enabled:tasks.append(asyncio.create_task(event_loop()))
        if bag_enabled:tasks.append(asyncio.create_task(bag_loop()))
        if dialogue_enabled:tasks.append(asyncio.create_task(dialogue_loop()))
        if character_enabled:tasks.append(asyncio.create_task(character_loop()))
        if solo_enabled:tasks.append(asyncio.create_task(solo_loop()))
        if checkpoint_repo is not None and c.id==1:tasks.append(asyncio.create_task(checkpoint_loop()))
        done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        await c.close()
        publish(outgoing,c,'offline')
        publish_gameplay(game_state,c,'offline')
        if progress_enabled:write_atomic(progress_file,encode_progress('offline',c.id or 0,-1,{}))
        if event_enabled:write_atomic(event_file,encode_event_status('offline',c.id or 0))
        if bag_enabled:write_atomic(bag_state_file,encode_bag('offline',c.id or 0))
        if dialogue_enabled:
            write_atomic(dialogue_in,encode_dialogue('offline',c.id or 0))
            # Delete only this bridge epoch's own completed/pending outbox.
            for _,path in dialogue_decisions():path.unlink(missing_ok=True)
        if character_enabled:write_atomic(character_file,encode_character('offline',c.id or 0))
        if solo_enabled:write_atomic(solo_file,encode_solo('offline',c.id or 0))
        if pending is not None:
            write_atomic(receipt,f'{pending}\tunknown\tconnection ended before receipt\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',default='127.0.0.1')
    parser.add_argument('--port',type=int,default=38765)
    parser.add_argument('--name',required=True)
    parser.add_argument('--dir',required=True,type=Path)
    parser.add_argument('--password',default='')
    parser.add_argument('--resume')
    a=parser.parse_args()
    try:
        asyncio.run(run_bridge(a.host,a.port,a.name,a.dir,a.password,a.resume))
    except KeyboardInterrupt:
        pass
    except (OSError,ProtocolError,EOFError,asyncio.TimeoutError) as exc:
        raise SystemExit(str(exc))






