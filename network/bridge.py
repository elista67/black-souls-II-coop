"""Local file bridge for an RGSS3 client that cannot use Python sockets in-game.

The engine adapter writes position.tsv. The bridge publishes peers.tsv.
No game files are changed by this program.
"""
import argparse
import asyncio
import os
import tempfile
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
from reverse_ipc import (read_reverse_command,encode_reverse_status,encode_reverse_observation,
                         encode_reverse_stats,encode_reverse_input,encode_reverse_bag,encode_reverse_character,
                         encode_reverse_settlement,encode_reverse_result,encode_reverse_parity,encode_reverse_escape_result,
                         encode_reverse_partial,encode_reverse_partial_reward,encode_reverse_owner,encode_reverse_current_bag,encode_reverse_item_status,encode_reverse_owner_terminal)
from reverse_battle import LOCKED_PHASES
from partner_hud import PeerDisplay, read_local, file_stamp
from map_signal_ipc import read_signal_command,encode_signals
from checkpoint_idle import read_native_idle

POLL = 0.1
HEARTBEAT_INTERVAL = 2.0
HEARTBEAT_TIMEOUT = 10.0

def write_atomic(path, content):
    # Exclusive random temp in the destination directory: never truncate a
    # preexisting hardlink/symlink left at the old predictable PID-based name.
    fd,name=tempfile.mkstemp(prefix='.'+path.name+'.',suffix='.tmp',dir=path.parent)
    tmp=Path(name)
    try:
        with os.fdopen(fd,'w',encoding='ascii',newline='\n') as f:
            f.write(content)
        for attempt in range(5):
            try:
                os.replace(tmp,path)
                return
            except PermissionError:
                if attempt==4:raise
                time.sleep(.01)
    finally:
        # Only the name created by this invocation, even after encoding or
        # retry failures. Existing unrelated temporary names stay untouched.
        tmp.unlink(missing_ok=True)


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

def read_position_after(path,initial_stamp):
    """Resume waits for an actual new native row, not a prior-launch file."""
    before=file_stamp(path)
    if before is None or before==initial_stamp or not 0<=time.time_ns()-before<2_500_000_000:
        return None
    data=read_position(path)
    return data if data is not None and file_stamp(path)==before else None


def publish(path, client, status):
    snap=client.snapshot or {'revision':-1,'players':[]}
    out=['\t'.join(map(str,('BS2COOP1',status,client.id or 0,snap['revision'])))]
    if status=='online':
        for p in snap['players']:
            pos=p['position']
            if p['id'] != client.id and p['online'] and p.get('position_ready') is not False and pos is not None:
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

async def run_bridge(host, port, name, folder, password='', resume=None, ready=None, progress_enabled=False,event_enabled=False,checkpoint_repo=None,build_id=None,resume_token_file=None,bag_enabled=False,dialogue_enabled=False,character_enabled=False,solo_enabled=False,reverse_enabled=False,reverse_parity_enabled=False,reverse_partial_death_enabled=False,reverse_owner_escape_enabled=False,reverse_item1_enabled=False,reverse_owner_terminal_enabled=False,checkpoint_commit=None,checkpoint_idle_reporting=False,autosave_enabled=False,expected_slot=None,solo_checkpoint_enabled=False):
    if autosave_enabled and (not checkpoint_idle_reporting or checkpoint_repo is None or checkpoint_commit is None):
        raise ValueError('autosave requires authoritative local checkpoint commit and native idle heartbeat')
    if reverse_parity_enabled and not reverse_enabled:raise ValueError('reverse parity requires reverse lane')
    if reverse_owner_escape_enabled and not reverse_parity_enabled:raise ValueError('owner escape requires private reverse parity')
    if reverse_partial_death_enabled and not reverse_parity_enabled:raise ValueError('partial death requires private reverse parity')
    if reverse_owner_terminal_enabled and not reverse_owner_escape_enabled:raise ValueError('host-only terminal requires private owner escape')
    if reverse_item1_enabled and not reverse_enabled:raise ValueError('item1 requires private reverse lane')
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    c=Client()
    incoming=folder/'position.tsv'
    resume_position_stamp=file_stamp(incoming) if resume is not None else None
    avatar_file=folder/'avatar.tsv'
    hud=PeerDisplay()
    hud_local=folder/'hud-local.tsv'
    hud_peer=folder/'hud-peer.tsv'
    hud_stamp=file_stamp(hud_local)
    def publish_hud(status):
        # Optional display failures must never abort the gameplay bridge.
        try:write_atomic(hud_peer,hud.encode(status,c.id or 0))
        except OSError:pass
    publish_hud('connecting')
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
    signal_command=folder/'signal-command.tsv'
    signal_file=folder/'signals.tsv'
    # Ignore all existing commands, including a fresh one from an earlier bridge.
    write_atomic(signal_command,'')
    write_atomic(signal_file,encode_signals('connecting',0))
    signal_last=None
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
    if reverse_enabled and checkpoint_repo is not None and checkpoint_commit is None:
        raise ValueError('reverse checkpoint requires local authoritative commit')
    checkpoint_seen=set();checkpoint_busy=False;reverse_reserved=bool(reverse_enabled);owner_position_phase=None;owner_position_map=0
    if checkpoint_repo is not None:
        checkpoint_seen={p.stem for p in checkpoint_repo.root.glob('coop-*.tsv')}
    reverse_status_known=not reverse_enabled
    checkpoint_writer=folder/'checkpoint-writer.tsv'
    autosave_status=folder/'checkpoint-autosave.tsv'
    monitor_file=folder/'checkpoint-monitor.tsv'
    native_monitor=False
    if autosave_enabled:write_atomic(autosave_status,'BS2AUTOSAVE1\tbusy\n')
    if checkpoint_idle_reporting:write_atomic(monitor_file,'BS2CHECKPOINTMONITOR1\toff\n')
    solo_checkpoint_file=folder/'checkpoint-solo-ready.tsv'
    def publish_solo_ready(ready=False):
        if solo_checkpoint_enabled:
            write_atomic(solo_checkpoint_file,'BS2SOLOCHECKPOINT1\t'+('ready' if ready else 'busy')+'\n')
    publish_solo_ready()
    def publish_checkpoint_writer(state):
        if checkpoint_repo is not None and checkpoint_commit is not None:
            write_atomic(checkpoint_writer,'BS2CHECKPOINTWRITER1\t'+state+'\n')
    publish_checkpoint_writer("busy")
    async def checkpoint_loop():
        nonlocal checkpoint_busy
        if c.id!=1:return
        while True:
            publish_checkpoint_writer('busy')
            publish_solo_ready()
            for meta in sorted(checkpoint_repo.root.glob('coop-*.tsv')):
                if reverse_reserved and checkpoint_commit is None:break
                gen=meta.stem
                if gen in checkpoint_seen:continue
                checkpoint_seen.add(gen);checkpoint_busy=True
                try:
                    if reverse_reserved or not reverse_status_known:raise ValueError('checkpoint reverse lane reserved or unknown')
                    if checkpoint_commit is not None:
                        await checkpoint_commit(checkpoint_repo,gen)
                    else:
                        await asyncio.to_thread(checkpoint_repo.commit,gen)
                    write_atomic(folder/'checkpoint-result.tsv',f'{gen}\tcommitted\n')
                except (ValueError,OSError) as exc:
                    reason=str(exc).replace('\t',' ').replace('\n',' ')
                    write_atomic(folder/'checkpoint-result.tsv',f'{gen}\trejected\t{reason}\n')
                finally:checkpoint_busy=False
            writer_busy=checkpoint_busy or reverse_reserved or not reverse_status_known
            publish_checkpoint_writer('busy' if writer_busy else 'idle')
            if solo_checkpoint_enabled and not writer_busy and checkpoint_commit is not None:
                try:
                    state=await progress_request('checkpoint_solo_ready')
                    publish_solo_ready(state.get('ready') is True)
                except (ProtocolError,asyncio.TimeoutError):
                    publish_solo_ready()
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
    reverse_command=folder/'reverse-command.tsv';reverse_receipt=folder/'reverse-receipt.tsv'
    reverse_files={
        'status':(folder/'reverse-status.tsv',encode_reverse_status),
        'observation':(folder/'reverse-observation.tsv',encode_reverse_observation),
        'stats':(folder/'reverse-stats.tsv',encode_reverse_stats),
        'input':(folder/'reverse-input.tsv',encode_reverse_input),
        'bag':(folder/'reverse-bag-state.tsv',encode_reverse_bag),
        'character':(folder/'reverse-character-state.tsv',encode_reverse_character),
        'settlement':(folder/'reverse-settlement.tsv',encode_reverse_settlement),
        'result_host':(folder/'reverse-result-host.tsv',encode_reverse_result),
        'result_guest':(folder/'reverse-result-guest.tsv',encode_reverse_result)}
    if reverse_parity_enabled:
        reverse_files.update(parity=(folder/'reverse-parity.tsv',encode_reverse_parity),
                             escape_result=(folder/'reverse-escape-result.tsv',encode_reverse_escape_result))
    if reverse_partial_death_enabled:
        reverse_files.update(partial=(folder/'reverse-partial.tsv',encode_reverse_partial),
                             partial_reward=(folder/'reverse-partial-reward.tsv',encode_reverse_partial_reward))
    if reverse_owner_escape_enabled:
        reverse_files.update(owner=(folder/'reverse-owner.tsv',encode_reverse_owner))
    if reverse_owner_terminal_enabled:
        reverse_files.update(owner_terminal=(folder/'reverse-owner-terminal.tsv',encode_reverse_owner_terminal))
    if reverse_item1_enabled:
        reverse_files.update(current_bag=(folder/'reverse-current-bag.tsv',encode_reverse_current_bag),item_status=(folder/'reverse-item-status.tsv',encode_reverse_item_status))
    reverse_pending=None
    def reverse_publish(key,status,data=None):
        path,encoder=reverse_files[key];write_atomic(path,encoder(status,c.id or 0,data))
    if reverse_enabled:
        # Private opt-in only. Discard stale commands/receipts from an
        # earlier session; lease and offer IDs can repeat after restart.
        write_atomic(reverse_command,'');write_atomic(reverse_receipt,'')
        for key in reverse_files:reverse_publish(key,'connecting')
    async def reverse_loop():
        nonlocal reverse_pending,reverse_reserved,reverse_status_known,owner_position_phase,owner_position_map
        last=None;bag_cache=None;character_cache=None;cache_key=None
        while True:
            cmd=read_reverse_command(reverse_command,parity_enabled=reverse_parity_enabled,partial_death_enabled=reverse_partial_death_enabled,owner_escape_enabled=reverse_owner_escape_enabled,item1_enabled=reverse_item1_enabled,owner_terminal_enabled=reverse_owner_terminal_enabled)
            if cmd and cmd['request_id']!=last:
                last=cmd.pop('request_id');kind=cmd.pop('type')
                reverse_pending=last
                try:
                    if kind=='reverse_offer' and c.id==1:
                        if checkpoint_repo is not None and (checkpoint_busy or any(p.stem not in checkpoint_seen for p in checkpoint_repo.root.glob('coop-*.tsv'))):
                            raise ProtocolError('local checkpoint is pending')
                        # Reserve before await so checkpoint_loop cannot
                        # start while the server is deciding the offer.
                        reverse_reserved=True
                        publish_checkpoint_writer('busy')
                    response=await progress_request(kind,**cmd);response['request_id']=last
                except ProtocolError as exc:
                    response={'type':'command_error','request_id':last,'reason':str(exc)}
                except asyncio.TimeoutError:
                    write_atomic(reverse_receipt,f'{last}\tunknown\tserver receipt timed out\n')
                    response=None
                if response is not None:publish_receipt(reverse_receipt,response)
                reverse_pending=None
            try:
                status=await progress_request('reverse_status')
                reverse_publish('status','online',status)
                lease,offer=status['lease_id'],status['offer_id']
                reverse_reserved=c.id==1 and bool(offer) and status['phase'] in LOCKED_PHASES
                reverse_status_known=True
                if reverse_item1_enabled:
                    if lease and offer and status.get('bag_ready'):
                        current=await progress_request('reverse_current_bag',lease_id=lease,offer_id=offer)
                        item_status=await progress_request('reverse_item_status',lease_id=lease,offer_id=offer)
                        if (current.get('lease_id')!=lease or current.get('offer_id')!=offer or
                                item_status.get('lease_id')!=lease or item_status.get('offer_id')!=offer or
                                item_status.get('item_revision')!=current.get('item_revision') or
                                item_status.get('observation_seq')!=status['observation_seq']):
                            raise ProtocolError('reverse current item status generation changed')
                        reverse_publish('current_bag','online',current)
                        reverse_publish('item_status','online',item_status)
                    else:
                        reverse_publish('current_bag','online')
                        reverse_publish('item_status','online')
                settlement=await progress_request('reverse_settlement_status')
                if settlement.get('lease_id')!=lease or settlement.get('offer_id')!=offer or settlement.get('phase')!=status['phase']:
                    raise ProtocolError('reverse settlement generation changed')
                reverse_publish('settlement','online',settlement)
                if reverse_parity_enabled:
                    parity=await progress_request('reverse_parity_status')
                    if parity.get('lease_id')!=lease or parity.get('offer_id')!=offer:
                        raise ProtocolError('reverse parity generation changed')
                    reverse_publish('parity','online',parity)
                    escaped=parity.get('escape_result')
                    if status['phase']=='escape_committed':
                        if not parity.get('enabled') or not escaped or escaped.get('lease_id')!=lease or escaped.get('offer_id')!=offer:
                            raise ProtocolError('reverse escape result generation changed')
                        result=await progress_request('reverse_escape_result',lease_id=lease,offer_id=offer,
                                                      observation_seq=escaped['observation_seq'],input_id=escaped['input_id'])
                        if any(result.get(k)!=escaped.get(k) for k in ('lease_id','offer_id','observation_seq','input_id','result','participant_slot')):
                            raise ProtocolError('reverse escape result changed')
                        reverse_publish('escape_result','online',result)
                    else:reverse_publish('escape_result','online')
                if reverse_partial_death_enabled:
                    partial=await progress_request('reverse_partial_status')
                    if (partial.get('lease_id')!=lease or partial.get('offer_id')!=offer or partial.get('phase')!=status['phase']):
                        raise ProtocolError('reverse partial generation changed')
                    reverse_publish('partial','online',partial)
                    if (partial.get('enabled') and partial.get('dead_slot')==c.id and
                            partial.get('host_reward_staged') and partial.get('guest_reward_staged') and status['phase']=='settlement_required'):
                        q=await progress_request('reverse_partial_reward_result',lease_id=lease,offer_id=offer,
                                                 observation_seq=partial['observation_seq'],proof_seq=partial['proof_seq'],participant_slot=c.id)
                        if (q.get('participant_slot')!=c.id or any(q.get(k)!=partial.get(k) for k in
                                ('lease_id','offer_id','observation_seq','proof_seq','bag_revision','character_revision'))):
                            raise ProtocolError('reverse partial reward generation changed')
                        reverse_publish('partial_reward','online',q)
                    else:reverse_publish('partial_reward','online')
                if reverse_owner_escape_enabled:
                    owner=await progress_request('reverse_owner_status')
                    if any(owner.get(k)!=status.get(k) for k in ('lease_id','offer_id','phase','observation_seq')):
                        raise ProtocolError('reverse owner generation changed')
                    reverse_publish('owner','online',owner)
                    if reverse_owner_terminal_enabled:
                        reverse_publish('owner_terminal','online',owner)
                    elif owner.get('host_only_result') in (1,2):
                        raise ProtocolError('host-only terminal proof requires private bridge gate')
                    if owner.get('enabled'):
                        owner_position_phase=('held_departure' if owner.get('departure_id') and status['phase'] not in ('owner_departed','owner_rejoin_permitted','retired') else status['phase'])
                        owner_position_map=status['origin'][0]
                    else:owner_position_phase=None
                if status['phase']=='committed':
                    for participant,key in ((1,'result_host'),(2,'result_guest')):
                        result=await progress_request('reverse_'+key,lease_id=lease,offer_id=offer,observation_seq=settlement['observation_seq'])
                        if (result.get('lease_id')!=lease or result.get('offer_id')!=offer or
                                result.get('observation_seq')!=settlement['observation_seq'] or result.get('participant_slot')!=participant or
                                any(result.get(k)!=settlement[k] for k in ('bag_revision','character_revision'))):
                            raise ProtocolError('reverse committed result generation changed')
                        if result.get('result')==1 and not reverse_owner_terminal_enabled:
                            raise ProtocolError('host-only escape result requires private bridge gate')
                        if reverse_owner_terminal_enabled and reverse_owner_escape_enabled and owner.get('host_only'):
                            if owner.get('host_only_result')!=result.get('result') or owner.get('host_only_proof_seq',0)<=0:
                                raise ProtocolError('host-only terminal result proof changed')
                        reverse_publish(key,'online',result)
                else:
                    for key in ('result_host','result_guest'):reverse_publish(key,'online')
                if not lease:
                    cache_key=bag_cache=character_cache=None
                    for key in ('observation','stats','input','bag','character','settlement','result_host','result_guest'):reverse_publish(key,'online')
                else:
                    obs=await progress_request('reverse_observation',lease_id=lease)
                    # Queries are separate and could race a newer lease or
                    # permit. Never publish mismatched data as the current
                    # status; consumer also checks all lease/offer/seq tags.
                    if obs.get('lease_id')!=lease or obs.get('offer_id')!=offer or obs.get('observation',{}).get('seq')!=status['observation_seq']:
                        raise ProtocolError('reverse observation generation changed')
                    reverse_publish('observation','online',obs);reverse_publish('stats','online',obs)
                    if offer:
                        key=(lease,offer)
                        if key!=cache_key:
                            bag_cache=character_cache=None;cache_key=key
                        if character_cache is None:
                            character_cache=await progress_request('reverse_character_status',lease_id=lease,offer_id=offer)
                        if status['bag_ready'] and bag_cache is None:
                            bag_cache=await progress_request('reverse_bag_status',lease_id=lease,offer_id=offer)
                        reverse_publish('character','online',character_cache)
                        reverse_publish('bag','online',bag_cache or {'lease_id':lease,'offer_id':offer})
                        if status['phase'] in ('joined','owner_departed'):
                            inp=await progress_request('reverse_input',lease_id=lease,offer_id=offer)
                            if inp.get('observation_seq')!=status['observation_seq']:raise ProtocolError('reverse input observation changed')
                            pending=inp.get('input')
                            if pending:
                                rid=pending['id'];seq=inp['observation_seq'];options=[];cursor=0
                                while cursor is not None:
                                    page=await progress_request('reverse_options',lease_id=lease,offer_id=offer,
                                                                observation_seq=seq,input_id=rid,cursor=cursor)
                                    if (page.get('lease_id')!=lease or page.get('offer_id')!=offer or
                                            page.get('observation_seq')!=seq or page.get('input_id')!=rid):
                                        raise ProtocolError('reverse input page changed')
                                    rows=page.get('options')
                                    nxt=page.get('next_cursor')
                                    if not isinstance(rows,list) or (nxt is not None and (not isinstance(nxt,int) or nxt<=cursor)):
                                        raise ProtocolError('invalid reverse options page')
                                    options.extend(rows)
                                    if len(options)>64:raise ProtocolError('reverse options exceed bound')
                                    cursor=nxt
                                if len(options)!=pending['option_count']:raise ProtocolError('reverse option count changed')
                                pending=dict(pending,options=options);inp=dict(inp,input=pending)
                            reverse_publish('input','online',inp)
                        else:reverse_publish('input','online',{'lease_id':lease,'offer_id':offer,'observation_seq':obs['observation']['seq']})
                    else:
                        cache_key=bag_cache=character_cache=None
                        for key in ('input','bag','character'):reverse_publish(key,'online')
            except (ProtocolError,ValueError,KeyError,asyncio.TimeoutError):
                reverse_status_known=False
                publish_checkpoint_writer('busy')
                # Optional observation must never kill the original bridge
                # merely because a solo lease ended between separate reads.
                for key in ('observation','stats','input','bag','character','settlement','result_host','result_guest'):reverse_publish(key,'online')
                if reverse_parity_enabled:
                    for key in ('parity','escape_result'):reverse_publish(key,'online')
                if reverse_partial_death_enabled:
                    for key in ('partial','partial_reward'):reverse_publish(key,'online')
                if reverse_owner_escape_enabled:
                    reverse_publish('owner','online')
                    owner_position_phase='unknown'
                if reverse_owner_terminal_enabled:reverse_publish('owner_terminal','online')
                if reverse_item1_enabled:
                    for key in ('current_bag','item_status'):reverse_publish(key,'online')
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
    async def signal_loop():
        nonlocal signal_last
        disabled=False
        while True:
            try:off=(folder/'signals-off.txt').exists() or (folder.parent/'bs2_coop_map_signals'/'signals-off.txt').exists()
            except OSError:off=True
            if off:
                cmd=read_signal_command(signal_command)
                if cmd:signal_last=cmd['signal_id'] # never replay a disabled cue
                if not disabled:
                    try:write_atomic(signal_file,encode_signals('offline',c.id))
                    except OSError:pass
                disabled=True
                await asyncio.sleep(.5)
                continue
            disabled=False
            cmd=read_signal_command(signal_command)
            if cmd and cmd['signal_id']!=signal_last:
                signal_last=cmd['signal_id']
                try:await progress_request('signal_send',**cmd)
                except (ProtocolError,asyncio.TimeoutError):pass # optional cue; nonfatal
            start=time.monotonic()
            try:
                status=await progress_request('signal_status')
                # Subtract full round trip conservatively; a delayed reply
                # must not extend an expired cue's lifetime on the client.
                row=status.get('signal')
                if isinstance(row,dict) and type(row.get('remaining_ms')) is int:
                    row=dict(row,remaining_ms=max(0,row['remaining_ms']-int((time.monotonic()-start)*1000)))
                    status=dict(status,signal=row)
            except (ProtocolError,asyncio.TimeoutError):
                status=None
            try:write_atomic(signal_file,encode_signals('online',c.id,status))
            except OSError:pass # stale file will be hidden by map adapter
            await asyncio.sleep(.5)

    async def native_idle_loop():
        sequence=0;last_idle=False
        while True:
            row=read_native_idle(folder/'checkpoint-idle.tsv')
            # Send each advancing native sequence once. A stalled/replayed
            # heartbeat never refreshes server TTL. Explicit busy on stale,
            # invalid or backwards input. A native restart requires a new
            # bridge/launch, rather than silently accepting a replay.
            if row is not None and row[0]>sequence:
                sequence,last_idle=row
                await progress_request('checkpoint_native_idle',idle=last_idle)
            elif last_idle and (row is None or row[0]<sequence or not row[1]):
                await progress_request('checkpoint_native_idle',idle=False)
                last_idle=False
            if autosave_enabled and c.id==1:
                result=await progress_request('checkpoint_ready')
                write_atomic(autosave_status,'BS2AUTOSAVE1\t'+('ready' if result.get('ready') is True else 'busy')+'\n')
            await asyncio.sleep(.2)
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
        await c.connect(host,port,name,password,resume,build_id,expected_slot=expected_slot)
        if checkpoint_idle_reporting:
            # One role-local status query before starting concurrent socket
            # readers. Ordinary sessions do not run the periodic monitor.
            if c.id==2:
                configured=await c.world_request('checkpoint_monitor')
                native_monitor=configured.get('enabled') is True
            elif c.id==1:native_monitor=bool(autosave_enabled)
            write_atomic(monitor_file,'BS2CHECKPOINTMONITOR1\t'+('on' if native_monitor else 'off')+'\n')
        if resume_token_file is not None:
            write_atomic(Path(resume_token_file),c.token+'\n')
            print(f'Connected as player {c.id}; reconnect token stored locally.',flush=True)
        else:
            print(f'Connected as player {c.id}; resume token (keep private): {c.token}',flush=True)
        if ready is not None:
            ready.set()
        pong_received=asyncio.Event()
        async def heartbeat_loop():
            # This stays active even while the game is idle or its window loses
            # focus. Cached snapshots alone do not prove TCP liveness.
            while True:
                pong_received.clear()
                await send(c.writer,{'type':'ping'})
                try:
                    await asyncio.wait_for(pong_received.wait(),HEARTBEAT_TIMEOUT)
                except TimeoutError:
                    raise ProtocolError('connection heartbeat timed out') from None
                await asyncio.sleep(HEARTBEAT_INTERVAL)
        async def from_game():
            nonlocal last_request,pending,hud_stamp
            last=None
            awaiting_resume_position=resume is not None
            last_avatar=None
            was_in_battle=False
            was_reverse_reserved=False
            was_owner_phase=None
            last_heartbeat=0.0
            last_hud_send=0.0
            while True:
                if c.snapshot is not None and time.monotonic()-last_heartbeat >= .5:
                    publish(outgoing,c,'online')
                    publish_gameplay(game_state,c,'online')
                    last_heartbeat=time.monotonic()
                    publish_hud('online')
                if time.monotonic()-last_hud_send >= .5:
                    report=read_local(hud_local,hud_stamp)
                    if report is not None:
                        hud_stamp,data=report
                        await send(c.writer,{'type':'hud_report','data':data})
                        last_hud_send=time.monotonic()
                b=(c.snapshot or {}).get('battle')
                in_battle=bool(b and b['status']=='active')
                if was_in_battle and not in_battle:last=None
                was_in_battle=in_battle
                # Native reverse death may move the actual host to its
                # bonfire while the server deliberately retains escrow.
                # Never consume a rejected/held local position; announce
                # current coordinates once exact reverse status unlocks.
                reserved=bool(c.id==1 and reverse_reserved)
                if was_reverse_reserved and not reserved:last=None
                was_reverse_reserved=reserved
                phase=owner_position_phase if c.id==2 and reverse_owner_escape_enabled else None
                if phase!=was_owner_phase:last=None
                was_owner_phase=phase
                p=read_position_after(incoming,resume_position_stamp) if awaiting_resume_position else read_position(incoming)
                if p is not None:awaiting_resume_position=False
                detached=phase=='owner_departed' and p is not None and p[0]==owner_position_map
                owner_held=phase in ('unknown','held_departure','owner_escape_reserved','owner_rejoin_permitted','owner_departed')
                if not reserved and p is not None and p!=last and (detached or not in_battle and not owner_held):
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
                if msg['type']=='hud_peer':
                    if hud.receive(msg,c.id):publish_hud('online')
                    continue
                if msg=={'type':'pong'}:
                    pong_received.set()
                elif msg['type']=='snapshot':
                    hud.presence(c.snapshot,c.id)
                    publish_hud('online')
                    publish(outgoing,c,'online')
                    publish_gameplay(game_state,c,'online')
                elif msg['type'] in ('command_result','command_error') and msg.get('request_id') is not None:
                    if msg['request_id']==pending:
                        publish_receipt(receipt,msg)
                        pending=None
                elif msg['type']=='error':
                    raise ProtocolError(msg['reason'])
        tasks=[asyncio.create_task(from_game()),asyncio.create_task(to_game()),asyncio.create_task(signal_loop()),asyncio.create_task(heartbeat_loop())]
        if c.id==2:tasks.append(asyncio.create_task(battle_option_loop()))
        if progress_enabled:tasks.append(asyncio.create_task(progress_loop()))
        if event_enabled:tasks.append(asyncio.create_task(event_loop()))
        if bag_enabled:tasks.append(asyncio.create_task(bag_loop()))
        if dialogue_enabled:tasks.append(asyncio.create_task(dialogue_loop()))
        if character_enabled:tasks.append(asyncio.create_task(character_loop()))
        if solo_enabled:tasks.append(asyncio.create_task(solo_loop()))
        if reverse_enabled:tasks.append(asyncio.create_task(reverse_loop()))
        if checkpoint_repo is not None and c.id==1:tasks.append(asyncio.create_task(checkpoint_loop()))
        if native_monitor:tasks.append(asyncio.create_task(native_idle_loop()))
        done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        await c.close()
        publish_hud('offline')
        publish(outgoing,c,'offline')
        publish_gameplay(game_state,c,'offline')
        try:write_atomic(signal_file,encode_signals('offline',c.id or 0))
        except OSError:pass # optional display output
        if progress_enabled:write_atomic(progress_file,encode_progress('offline',c.id or 0,-1,{}))
        if event_enabled:write_atomic(event_file,encode_event_status('offline',c.id or 0))
        if bag_enabled:write_atomic(bag_state_file,encode_bag('offline',c.id or 0))
        if dialogue_enabled:
            write_atomic(dialogue_in,encode_dialogue('offline',c.id or 0))
            # Delete only this bridge epoch's own completed/pending outbox.
            for _,path in dialogue_decisions():path.unlink(missing_ok=True)
        if character_enabled:write_atomic(character_file,encode_character('offline',c.id or 0))
        if solo_enabled:write_atomic(solo_file,encode_solo('offline',c.id or 0))
        publish_checkpoint_writer('busy')
        publish_solo_ready()
        if autosave_enabled:write_atomic(autosave_status,'BS2AUTOSAVE1\tbusy\n')
        if checkpoint_idle_reporting:write_atomic(monitor_file,'BS2CHECKPOINTMONITOR1\toff\n')
        if reverse_enabled:
            for key in reverse_files:reverse_publish(key,'offline')
            if reverse_pending is not None:write_atomic(reverse_receipt,f'{reverse_pending}\tunknown\tconnection ended before receipt\n')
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






