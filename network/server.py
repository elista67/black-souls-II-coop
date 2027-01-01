"""Two-player session server. No original game assets or scripts required."""
import argparse
import copy
import asyncio
import hmac
import ipaddress
import secrets
import re
from dataclasses import dataclass
from protocol import VERSION, MAX_FRAME, ProtocolError, receive, send, position, integer
from gameplay import Battle, World, CommandError, ENCOUNTER
from battle_observation import BattleObservation
from battle_input_queue import BattleInputQueue
from avatar_profile import validate_avatar
from world_progress_store import ProgressStore
from event_intents import EventIntents,TTL
from guest_bag import GuestBag
from guest_character import GuestCharacter
from dialogue import Dialogue
from solo_battle import SoloBattle
from reverse_battle import ReverseBattle,REVERSE_COMMANDS,REVERSE_QUERIES
from partner_hud import relay_report, MIN_SEND_INTERVAL
from map_signals import MapSignals
import time
from checkpoint_idle import NativeIdle
from expanded_progress_rules import LEGACY_BUILD_PROFILE,FULL_BUILD_PROFILE,FULL_ORIGINAL_SHA,FULL_PATCHED_CANDIDATE_SHA,validate_build_profile
from story_event_rules import all_event_rules
from story_progress_rules import story_rules

# Established peers must send a complete frame within this monotonic deadline.
# The production bridge sends regular pings even with no native game movement.
ESTABLISHED_IDLE_TIMEOUT = 20.0

@dataclass
class Player:
    slot: int
    name: str
    token: str
    writer: object = None
    pos: object = None
    avatar: object = None
    hud_sent_at: object = None
    position_confirmed: bool = True

class Session:
    def __init__(self, password='', save_path=None, progress_rules=None, progress_path=None, event_rules=(), build_id=None, reverse_parity=False, reverse_partial_death=False, reverse_owner_escape=False,reverse_strict_skill=False,reverse_item1=False,reverse_owner_terminal=False,reverse_enabled=False,autosave_enabled=False,solo_checkpoint_enabled=False,build_profile=LEGACY_BUILD_PROFILE):
        reverse_flags=(reverse_enabled,reverse_parity,reverse_partial_death,reverse_owner_escape,
                       reverse_strict_skill,reverse_item1,reverse_owner_terminal)
        if any(type(v) is not bool for v in reverse_flags):raise ValueError('reverse flags must be booleans')
        if not reverse_enabled and any(reverse_flags[1:]):raise ValueError('private reverse lane must be explicitly enabled')
        self.build_profile=validate_build_profile(build_profile)
        # No client chooses this profile. A full-only server must bind the
        # exact verified local archive/mode fingerprint; no nil/generic build.
        from portable_session import BUILD_TAG,REVERSE_BUILD_TAG
        from archive_profile import classify_archive_hashes,profile_session_build_id
        full=classify_archive_hashes(FULL_PATCHED_CANDIDATE_SHA,FULL_ORIGINAL_SHA)
        def full_fingerprint(reverse):
            return profile_session_build_id(full,BUILD_TAG,reverse,REVERSE_BUILD_TAG)
        event_rules=frozenset(event_rules)
        full_build=full_fingerprint(reverse_enabled)
        if self.build_profile==FULL_BUILD_PROFILE:
            if build_id!=full_build or progress_rules!=story_rules(build_profile):
                raise ValueError('full profile requires exact build and world rules')
            if not set(event_rules) or not set(event_rules)<=all_event_rules(build_profile):
                raise ValueError('full profile has unreviewed event rules')
        elif build_id in (full_fingerprint(False),full_fingerprint(True)):
            raise ValueError('full build fingerprint cannot select legacy rules')
        self.reverse_enabled=reverse_enabled
        if type(autosave_enabled) is not bool:raise ValueError("autosave must be boolean")
        self.autosave_enabled=autosave_enabled
        if type(solo_checkpoint_enabled) is not bool:raise ValueError("solo checkpoint must be boolean")
        self.solo_checkpoint_enabled=solo_checkpoint_enabled
        self.native_idle=NativeIdle()
        self.password = password
        if build_id is not None and (not isinstance(build_id,str) or not re.fullmatch(r"[a-f0-9]{64}",build_id)):
            raise ValueError("invalid compatibility fingerprint")
        self.build_id=build_id
        self.players = {}
        self.revision = 0
        self.lock = asyncio.Lock()
        self.connections = set()
        self.world = World(save_path)
        self.progress = ProgressStore(progress_rules or {}, progress_path)
        self.event_intents = EventIntents(event_rules)
        self.guest_bag=GuestBag()
        self.guest_character=GuestCharacter()
        self.dialogue=Dialogue()
        self.solo=SoloBattle(build_profile=self.build_profile)
        self.reverse=ReverseBattle(parity_enabled=reverse_parity,partial_death_enabled=reverse_partial_death,owner_escape_enabled=reverse_owner_escape,strict_skill_enabled=reverse_strict_skill,item1_enabled=reverse_item1,owner_terminal_enabled=reverse_owner_terminal,build_profile=self.build_profile)
        self.battle = None
        self.observed_battle = BattleObservation()
        self.battle_input = BattleInputQueue()
        self.map_signals=MapSignals()

    def checkpoint_resources_idle(self):
        self.reverse.sync(self)
        return (not self.solo.locked() and not self.reverse.host_locked(self) and
                not self.reverse.settlement_locked(self) and self.observed_battle.state!='active' and
                not (self.battle is not None and self.battle.status=='active') and
                self.event_intents.snapshot() is None and self.dialogue.value is None and
                self.guest_character.snapshot()['equip_request'] is None and self.battle_input.pending is None)

    def checkpoint_session_idle(self):
        # The solo-enabled launcher must not let a stale offline witness
        # cross over into a two-online commit while the guest resumes but
        # has not yet published a fresh, advancing native position.
        return (self.online()=={1,2} and
                (not self.solo_checkpoint_enabled or set(self.confirmed_positions())=={1,2}) and
                self.checkpoint_resources_idle())

    def checkpoint_solo_ready(self):
        # A manual checkpoint may retain a disconnected guest's confirmed
        # state, never initialize a new guest or bypass an unresolved lease.
        return bool(self.solo_checkpoint_enabled and not self.autosave_enabled and
                    self.online()=={1} and 2 in self.players and set(self.confirmed_positions())=={1} and
                    self.guest_bag.bag is not None and self.guest_character.value is not None and
                    self.guest_character.value['hp']>0 and self.checkpoint_resources_idle())

    def autosave_ready(self):
        return bool(self.autosave_enabled and self.native_idle.ready() and self.checkpoint_session_idle() and
                    self.guest_bag.bag is not None and self.guest_character.value is not None and
                    self.guest_character.value['hp']>0)

    async def commit_local_checkpoint(self,repo,generation):
        # Local host bridge only: validate and commit under the command lock.
        async with self.lock:
            if not (self.autosave_ready() if self.autosave_enabled else (self.checkpoint_session_idle() or self.checkpoint_solo_ready())):
                raise ValueError('checkpoint session not idle')
            if repo.rules!=self.progress.rules or repo.build_profile!=self.build_profile:raise ValueError('checkpoint repository schema differs from session')
            if self.build_profile==FULL_BUILD_PROFILE and (repo.build_binding is None or repo.build_binding.session_build_id!=self.build_id):
                raise ValueError('checkpoint repository build fingerprint differs from session')
            # The local host stages the complete allowlisted snapshot. Live
            # progress includes only keys actually synchronized so far. The
            # repository requires the entire exact schema; every live key and
            # the revision must still match. Leave unobserved values out of the
            # active session; they are restored only from the committed save.
            meta=repo.read_meta(generation)
            if (meta['world_revision']!=self.progress.revision or
                any(meta['world'][k]!=v for k,v in self.progress.values.items()) or
                self.guest_bag.bag is None or meta.get('guest_bag')!=self.guest_bag.bag or
                self.guest_character.value is None or meta.get('guest_character')!=self.guest_character.value):
                raise ValueError('checkpoint staged state is stale')
            # No await between validation and bounded local atomic publication.
            return repo.commit(generation)

    def snapshot(self):
        return {'type': 'snapshot', 'revision': self.revision, 'players': [
            {'id': p.slot, 'name': p.name, 'online': p.writer is not None, 'position': p.pos, 'avatar':p.avatar,
             **({'position_ready':False} if p.writer is not None and p.pos is not None and not p.position_confirmed else {})}
            for p in sorted(self.players.values(), key=lambda p:p.slot)],
            'world':self.world.state, 'battle':self.battle.snapshot(self.online()) if self.battle else None, 'battle_observation':self.observed_battle.snapshot(self.online()), 'battle_input':self.battle_input.snapshot(self.online())}

    def online(self):
        return {i for i,p in self.players.items() if p.writer is not None}

    def confirmed_positions(self):
        # A retained reconnect coordinate is escrow evidence only until the
        # new native process publishes its own valid advancing position.
        return {i:p.pos for i,p in self.players.items() if p.writer is not None and
                p.pos is not None and p.position_confirmed}

    def command(self, player, msg):
        kind=msg['type']
        if kind=='signal_send':return self.map_signals.submit(player.slot,msg,self.players)
        if kind=='checkpoint_native_idle':
            if set(msg)!={'type','request_id','idle'} or msg.get('request_id') is None or type(msg.get('idle')) is not bool:
                raise CommandError('invalid native idle report')
            if self.autosave_enabled:self.native_idle.report(player.slot,msg['idle'])
            return False # no snapshot fan-out for heartbeat
        if kind in REVERSE_COMMANDS:
            if not self.reverse_enabled:raise CommandError('private reverse lane disabled')
            return self.reverse.command(player.slot,msg,self)
        self.reverse.sync(self)
        if self.reverse.phase=='escape_committed' and kind in ('solo_ack','solo_request','solo_approve','solo_death_start','solo_death_release'):
            raise CommandError('host must import own escape result before normal solo acknowledgement')
        if self.reverse.settlement_locked(self) and kind in ('solo_request','solo_approve','solo_finish','solo_ack','solo_cancel','solo_death_start','solo_death_release'):
            raise CommandError('reverse joint settlement owns native lease until both imports')
        if self.reverse.host_locked(self) and player.slot==1:
            if kind in ('battle_start','battle_action','world_patch','progress_set','dialogue_cursor') or (kind=='battle_observe' and msg.get('event') in ('start','join','host_join')) or (kind=='dialogue_report' and msg.get('active') is True):
                raise CommandError('host reserved for reverse native join')
        if kind=='solo_context':return self.solo.context(player.slot,msg)
        if kind=='solo_death_start':return self.solo.death_start(player.slot,msg,self)
        if kind=='solo_death_release':return self.solo.death_release(player.slot,msg,self)
        if kind=='solo_death_ack':return self.solo.death_ack(player.slot,msg)
        if kind=='solo_request':return self.solo.request(player.slot,msg,self)
        if kind=='solo_approve':return self.solo.approve(player.slot,msg,self)
        if kind=='solo_finish':
            changed=self.solo.finish(player.slot,msg,self);self.reverse.sync(self);return changed
        if kind=='solo_ack':
            changed=self.solo.ack(player.slot,msg);self.reverse.sync(self);return changed
        if kind=='solo_cancel':
            changed=self.solo.cancel(player.slot,msg);self.reverse.sync(self);return changed
        lease=self.solo.current()
        if lease is not None:
            if lease.get('kind')=='death' and kind in ('battle_start','battle_action'):
                raise CommandError('guest reserved for native death settlement')
            if kind in ('event_request','guest_equip_request','guest_equip_resolve'):
                raise CommandError('guest occupied by solo battle')
            if self.solo.combat_locked() and kind=='battle_observe' and (msg.get('event')=='join' or msg.get('event')=='start' and msg.get('guest_actor',0)):
                raise CommandError('guest reserved for solo battle')
            if self.solo.combat_locked() and kind in ('guest_bag_update','guest_character_update'):
                raise CommandError('guest state reserved for solo battle')
            if kind=='world_patch' and isinstance(msg.get('entries'),list) and any(isinstance(row,list) and len(row)==2 and row[0]==self.solo.flag() for row in msg['entries']):
                raise CommandError('solo battle owns this event flag')
        if msg['type']=='battle_observe':
            if player.slot!=1:
                raise CommandError('only host may report observed battles')
            changed=self.observed_battle.apply(msg)
            # Native guest combat has not started before approval. A valid
            # participating host observation wins a race against a request;
            # rejecting it would disable the host observation stream.
            if msg.get('event')=='join' or msg.get('event')=='start' and self.observed_battle.guest_actor:
                self.solo.cancel_requested()
            if msg.get('event') in ('end','leave'):self.battle_input.cancel()
            return changed
        if msg['type']=='battle_input_open':
            return self.battle_input.open(player.slot,msg,self.observed_battle,self.online())
        if msg['type']=='battle_input_choose':
            return self.battle_input.choose(player.slot,msg,self.observed_battle,self.online())
        if msg['type']=='battle_input_finish':
            return self.battle_input.finish(player.slot,msg,self.observed_battle,self.online())
        if msg['type'] in ('event_report','event_report_batch','event_request','event_resolve'):
            # Event cancel/reject still clears outstanding intents without
            # coordinates. Only new requests/accepted resolves need a map.
            positions=self.confirmed_positions()
            battle_active=self.observed_battle.state=='active' or bool(self.battle and self.battle.status=='active')
            handler={'event_report':self.event_intents.report,'event_report_batch':self.event_intents.report_batch,'event_request':self.event_intents.request,'event_resolve':self.event_intents.resolve}[msg['type']]
            return handler(player.slot,msg,positions,battle_active)
        if msg['type']=='dialogue_cursor':return self.dialogue.select(player.slot,msg)
        if msg['type']=='dialogue_report':
            positions=self.confirmed_positions()
            # A resumed host may close an already retained same-map dialogue
            # before its native position is confirmed. Never open a new one
            # from that stale coordinate; cursor/decision settlement remains.
            if (msg.get('active') is False and player.slot==1 and player.writer is not None and
                    1 not in positions and player.pos is not None):
                positions[1]=player.pos
            return self.dialogue.report(player.slot,msg,positions)
        if msg['type']=='guest_equip_request':
            active=self.observed_battle.state=='active' or bool(self.battle and self.battle.status=='active')
            return self.guest_character.request_equip(player.slot,msg,self.guest_bag.bag,active)
        if msg['type']=='guest_equip_resolve':return self.guest_character.resolve_equip(player.slot,msg)
        if msg['type']=='guest_character_offer':return self.guest_character.offer(player.slot,msg,self.online())
        if msg['type']=='guest_character_update':return self.guest_character.update(player.slot,msg)
        if msg['type']=='guest_bag_offer':return self.guest_bag.offer(player.slot,msg,self.online())
        if msg['type']=='guest_bag_update':return self.guest_bag.update(player.slot,msg)
        if msg['type']=='world_patch':
            if player.slot!=1:
                raise CommandError('only host may patch shared progress')
            return self.progress.patch(msg.get('expected_revision'),msg.get('entries'))['changed']
        if msg['type']=='progress_set':
            if player.slot!=1:
                raise CommandError('only host may confirm world changes')
            if self.battle and self.battle.status=='active':
                raise CommandError('world changes locked during battle')
            return self.world.set_flag(msg.get('key'),msg.get('value'),msg.get('expected_revision'))
        if msg['type']=='battle_start':
            if player.slot!=1:
                raise CommandError('only host may start battle')
            if msg.get('encounter')!=ENCOUNTER:
                raise CommandError('unknown prototype encounter')
            if ENCOUNTER in self.world.state['completed']:
                raise CommandError('encounter already completed')
            if self.battle and self.battle.status=='active':
                raise CommandError('battle already active')
            if self.online()!={1,2} or set(self.confirmed_positions())!={1,2}:
                raise CommandError('both players must be online with map positions')
            if self.players[1].pos['map_id']!=self.players[2].pos['map_id']:
                raise CommandError('both players must be on the same map')
            self.battle=Battle()
            return True
        if msg['type']=='battle_action':
            if self.battle is None:
                raise CommandError('no battle')
            trial=copy.deepcopy(self.battle)
            changed=trial.submit(player.slot,msg.get('battle_id'),msg.get('turn'),msg.get('action'),self.online())
            if changed:
                if trial.status=='won':self.world.complete(ENCOUNTER)
                self.battle=trial
            return changed
        raise ProtocolError('unknown message type')

    def world_query(self,msg,slot=None):
        if msg['type']=='signal_status':return self.map_signals.status(slot,msg,self.players)
        if msg['type']=='checkpoint_monitor':
            if slot not in (1,2) or set(msg)!={'type','request_id'}:raise CommandError('invalid checkpoint monitor query')
            return {'type':'checkpoint_monitor','enabled':self.autosave_enabled}
        if msg['type']=='checkpoint_solo_ready':
            if slot!=1 or set(msg)!={'type','request_id'}:raise CommandError('invalid solo checkpoint query')
            return {'type':'checkpoint_solo_ready','ready':self.checkpoint_solo_ready()}
        if msg['type']=='checkpoint_ready':
            if slot!=1 or set(msg)!={'type','request_id'}:raise CommandError('invalid checkpoint readiness query')
            return {'type':'checkpoint_ready','ready':self.autosave_ready()}
        if msg['type'] in REVERSE_QUERIES:
            if not self.reverse_enabled:raise CommandError('private reverse lane disabled')
            return self.reverse.query(slot,msg,self)
        if msg['type']=='solo_status':return self.solo.snapshot()
        if msg['type']=='dialogue_status':
            host=self.confirmed_positions().get(1)
            # Hide stale dialogue content, retaining the existing decision
            # receipt/history so an in-flight close can settle safely.
            return self.dialogue.snapshot(self.online() if host else self.online()-{1},
                                          host['map_id'] if host else None)
        if msg['type']=='guest_character_status':return self.guest_character.snapshot()
        if msg['type']=='guest_bag_status':
            known=msg.get('known_revision')
            if known is not None:
                if not integer(known,0,2**53-1):raise CommandError('invalid bag revision hint')
                if known==self.guest_bag.revision:
                    return {'type':'guest_bag_status','revision':known,'unchanged':True}
            return self.guest_bag.snapshot()
        if msg['type']=='battle_options':return self.battle_input.page(msg)
        if msg['type']=='event_status':
            targets=self.event_intents.fresh_targets()
            guest=self.players.get(2)
            if guest and guest.pos and guest.position_confirmed:
                p=guest.pos
                targets.sort(key=lambda t:(t.map_id!=p['map_id'],abs(t.x-p['x'])+abs(t.y-p['y']),t.event_id))
            rows=[dict(map_id=t.map_id,event_id=t.event_id,x=t.x,y=t.y) for t in targets]
            pending=self.event_intents.snapshot()
            return {'type':'event_status','target':rows[0] if rows else None,'targets':rows,'pending':pending,'result':self.event_intents.last_result}
        if msg['type']=='world_info':
            return {'type':'world_info','revision':self.progress.revision,'count':len(self.progress.values)}
        if msg['type']=='world_page':
            return dict(self.progress.page(msg.get('revision'),msg.get('cursor',0),msg.get('limit',32)),type='world_page')
        if msg['type']=='world_delta':
            # One delta per response prevents network frame overflow even for long keys.
            entries=self.progress.after(msg.get('revision'),1)
            return {'type':'world_delta','latest':self.progress.revision,'delta':entries[0] if entries else None}
        raise CommandError('unknown world query')

    def _disconnect_state(self,slot):
        self.map_signals.clear_active()
        self.native_idle.disconnect(slot)
        self.reverse.disconnect(slot,self)
        if not self.reverse.settlement_locked(self):
            self.solo.disconnect(slot)
            self.reverse.sync(self)

    async def broadcast(self):
        # Called only while holding the session lock, so snapshots have a total order.
        self.revision += 1
        while True:
            message = self.snapshot()
            active = [p for p in self.players.values() if p.writer is not None]
            results = await asyncio.gather(*(send(p.writer, message,allow_snapshot=True) for p in active), return_exceptions=True)
            changed = False
            for p, result in zip(active, results):
                if isinstance(result, BaseException):
                    p.writer.close()
                    p.writer = None
                    self._disconnect_state(p.slot)
                    changed = True
            if not changed:
                return
            self.revision += 1

    async def join(self, msg, writer):
        if msg.get('type') != 'hello' or type(msg.get('version')) is not int or msg['version'] != VERSION:
            raise ProtocolError('protocol version mismatch; send hello first')
        if self.build_id is not None:
            build=msg.get('build_id')
            if not isinstance(build,str) or not hmac.compare_digest(build.encode('utf-8','replace'),self.build_id.encode('ascii')):
                raise ProtocolError('game/mod build mismatch')
        supplied = msg.get('password', '')
        if not isinstance(supplied, str) or not hmac.compare_digest(supplied.encode('utf-8', 'replace'), self.password.encode('utf-8')):
            raise ProtocolError('incorrect session password')
        # The portable launcher binds its native role to the admitted slot.
        # Legacy reference clients may omit the hint; never allocate a different
        # slot or consume a valid resume token when the explicit role disagrees.
        expected = msg.get('expected_slot')
        if 'expected_slot' in msg and not integer(expected,1,2):
            raise ProtocolError('session role mismatch')
        token = msg.get('resume')
        if token is not None:
            if not isinstance(token, str):
                raise ProtocolError('invalid resume token')
            player = next((p for p in self.players.values() if hmac.compare_digest(token.encode('utf-8', 'replace'), p.token.encode())), None)
            if player is None or player.writer is not None:
                raise ProtocolError('resume token unknown or player already connected')
            if expected is not None and player.slot!=expected:
                raise ProtocolError('session role mismatch')
        else:
            name = msg.get('name')
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 24 or not name.isprintable():
                raise ProtocolError('name must be 1?24 printable characters')
            slot = next((i for i in (1, 2) if i not in self.players), None)
            if slot is None:
                raise ProtocolError('session full; disconnected players reserve their slots')
            if expected is not None and slot!=expected:
                raise ProtocolError('session role mismatch')
            player = Player(slot, name.strip(), secrets.token_urlsafe(24))
            self.players[slot] = player
        # Retain exact coordinates/sequence for settlement, but do not present
        # an offline connection last position as a fresh avatar/follow target.
        if token is not None and player.pos is not None:player.position_confirmed=False
        player.writer = writer
        try:
            await send(writer, {'type':'welcome', 'id':player.slot, 'resume':player.token,
                                'next_seq':0 if player.pos is None else player.pos['seq']+1})
        except BaseException:
            player.writer = None
            if token is None:
                del self.players[player.slot]
            raise
        return player

    async def handle(self, reader, writer):
        player = None
        self.connections.add(writer)
        try:
            hello = await asyncio.wait_for(receive(reader), 5)
            if hello is None:
                return
            async with self.lock:
                player = await self.join(hello, writer)
                await self.broadcast()
            while True:
                msg = await asyncio.wait_for(receive(reader), ESTABLISHED_IDLE_TIMEOUT)
                if msg is None:
                    break
                async with self.lock:
                    if player.writer is not writer:
                        break
                    if msg['type'] == 'position':
                        pos = position(msg)
                        if self.battle and self.battle.status=='active':
                            await send(writer,{'type':'command_error','reason':'movement locked during battle'})
                            continue
                        if player.slot==1 and self.reverse.host_locked(self) and player.pos is not None and any(pos[k]!=player.pos[k] for k in ('map_id','x','y')):
                            await send(writer,{'type':'command_error','reason':'host position reserved for reverse native join'})
                            continue
                        if not self.reverse.owner_position_allowed(player.slot,pos,self):
                            await send(writer,{'type':'command_error','reason':'owner position reserved or offmap during native departure'})
                            continue
                        if player.pos is None or pos['seq'] > player.pos['seq']:
                            if player.pos is None or player.pos['map_id']!=pos['map_id']:
                                self.map_signals.clear_active()
                            player.pos = pos
                            player.position_confirmed=True
                            self.reverse.owner_position_changed(player.slot,pos,self)
                            await self.broadcast()
                    elif msg['type'] == 'avatar':
                        try:
                            data=validate_avatar(msg.get('profile'))
                        except (CommandError,UnicodeError):
                            await send(writer,{'type':'command_error','reason':'invalid avatar profile'})
                        else:
                            if data!=player.avatar:
                                player.avatar=data
                                await self.broadcast()
                    elif msg['type'] == 'hud_report':
                        # Display-only telemetry with server-assigned identity.
                        # No snapshot/revision change, save or authoritative state.
                        now=time.monotonic()
                        if player.hud_sent_at is not None and now-player.hud_sent_at < MIN_SEND_INTERVAL:
                            continue
                        report=relay_report(msg,player.slot)
                        if report is None:continue
                        player.hud_sent_at=now
                        peer=self.players.get(3-player.slot)
                        if peer is not None and peer.writer is not None:
                            try:await send(peer.writer,report)
                            except (OSError,asyncio.TimeoutError,ProtocolError):pass
                    elif msg['type'] == 'ping':
                        await send(writer, {'type':'pong'})
                    else:
                        request=msg.get('request_id')
                        if request is not None and (not isinstance(request,str) or not 1<=len(request)<=32 or not request.isascii() or not request.isalnum()):
                            raise ProtocolError('invalid request ID')
                        try:
                            if msg['type'] in REVERSE_COMMANDS and request is None:raise CommandError('reverse command needs request ID')
                            if msg['type'] in REVERSE_QUERIES or msg['type'] in ('world_info','world_page','world_delta','event_status','battle_options','guest_bag_status','dialogue_status','guest_character_status','solo_status','signal_status','checkpoint_monitor','checkpoint_ready','checkpoint_solo_ready'):
                                if request is None:raise CommandError('world query needs request ID')
                                response=self.world_query(msg,player.slot)
                                await send(writer,dict(response,request_id=request))
                                continue
                            # Disk commits can be slow on a busy Windows drive.
                            # Keep the event loop responsive while the existing
                            # session lock preserves command order.
                            if msg['type'] in ('progress_set','battle_action','world_patch','solo_finish','reverse_settle_host','reverse_settle_guest','reverse_partial_death_finish','reverse_host_only_owner_confirm','reverse_host_only_finish'):
                                changed=await asyncio.to_thread(self.command,player,msg)
                            else:
                                changed=self.command(player,msg)
                        except CommandError as exc:
                            await send(writer,{'type':'command_error','reason':str(exc),'request_id':request})
                        else:
                            if changed and msg['type'] not in REVERSE_COMMANDS and msg['type']!='signal_send':await self.broadcast()
                            if request is not None:
                                await send(writer,{'type':'command_result','request_id':request,'changed':changed})
        except ProtocolError as exc:
            try:
                await send(writer, {'type':'error', 'reason':str(exc)})
            except (OSError, asyncio.TimeoutError):
                pass
        except (OSError, asyncio.TimeoutError, ConnectionError):
            pass
        finally:
            async with self.lock:
                if player and player.writer is writer:
                    player.writer = None
                    self._disconnect_state(player.slot)
                    await self.broadcast()
            self.connections.discard(writer)
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def close(self):
        writers = list(self.connections)
        for writer in writers:
            writer.close()
        await asyncio.gather(*(w.wait_closed() for w in writers), return_exceptions=True)

async def main(args):
    if not ipaddress.ip_address(args.bind).is_loopback and not args.password:
        raise SystemExit('For non-loopback binding, set a session password. Use a trusted LAN/VPN, not the public internet.')
    session = Session(args.password,args.save)
    server = await asyncio.start_server(session.handle, args.bind, args.port, limit=MAX_FRAME)
    print('Server:', ', '.join(str(s.getsockname()) for s in server.sockets), flush=True)
    try:
        async with server:
            await server.serve_forever()
    finally:
        await session.close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bind', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=38765)
    parser.add_argument('--password', default='')
    parser.add_argument('--save',help='Optional path to separate prototype progress JSON')
    try:
        asyncio.run(main(parser.parse_args()))
    except KeyboardInterrupt:
        pass
    except CommandError as exc:
        raise SystemExit(str(exc))



