"""Bounded host-authoritative request/response for one guest-controlled ATB action."""
from gameplay import CommandError
from protocol import integer

MAX_OPTIONS=64
PREVIEW_OPTIONS=12
MAX_TARGETS=8

class BattleInputQueue:
    def __init__(self):
        self.last_id=0
        self.pending=None

    @staticmethod
    def valid_living_actor(observed,p):
        # A request opened before an intervening death is stale even if
        # the same actor has since been resurrected. Preserve host cancel ACK.
        return (not observed.actor_dead(p['actor']) and observed.actor_death_seq.get(p['actor'],0)<=p['opened_seq'] and
                getattr(observed,'enemy_roster_seq',0)<=p['opened_seq'] and
                getattr(observed,'transform_stats_ready',lambda:True)())

    def open(self,slot,msg,observed,online):
        if slot!=1:raise CommandError('only host may open input')
        if self.pending is not None:raise CommandError('input already pending')
        if observed.state!='active' or online!={1,2}:raise CommandError('battle inactive or peer offline')
        if not getattr(observed,'transform_stats_ready',lambda:True)():raise CommandError('await native transformed roster stats')
        rid=msg.get('input_id')
        if not integer(rid,1,2**53-1) or rid!=self.last_id+1:
            raise CommandError('stale input request')
        actor=msg.get('actor')
        if not integer(actor,1,999999):raise CommandError('invalid actor')
        if getattr(observed,'location',None) is not None and actor!=observed.guest_actor:raise CommandError('guest is not participating')
        if observed.actor_dead(actor):raise CommandError('dead actor cannot choose actions')
        options=msg.get('options')
        if not isinstance(options,list) or not 1<=len(options)<=MAX_OPTIONS:
            raise CommandError('invalid option count')
        clean=[];seen=set()
        for option in options:
            if not isinstance(option,list) or len(option) not in (3,4):raise CommandError('invalid option')
            kind,item,targets=option[:3]
            quantity=option[3] if len(option)==4 else None
            if kind not in ('skill','item','escape') or not integer(item,0 if kind=='escape' else 1,0 if kind=='escape' else 999999):
                raise CommandError('invalid skill, item or escape')
            if kind=='escape' and (targets!=[-1] or len(option)!=3 or getattr(observed,'location',None) is None):raise CommandError('invalid escape option')
            if not isinstance(targets,list) or not 1<=len(targets)<=MAX_TARGETS or any(not integer(t,-1,63) for t in targets):
                raise CommandError('invalid target list')
            if len(option)==4 and (kind!='item' or not integer(quantity,1,999999)):raise CommandError('invalid item quantity')
            if len(set(targets))!=len(targets) or (kind,item) in seen:raise CommandError('duplicate choice')
            seen.add((kind,item))
            clean.append([kind,item,sorted(targets)]+([quantity] if len(option)==4 else []))
        self.last_id=rid
        self.pending={'id':rid,'actor':actor,'options':clean,'choice':None,'opened_seq':observed.seq}
        roster_seq=getattr(observed,'enemy_roster_seq',0)
        if roster_seq:self.pending['roster_seq']=roster_seq
        return True

    def choose(self,slot,msg,observed,online):
        if slot!=2:raise CommandError('only guest may choose')
        if observed.state!='active' or online!={1,2}:raise CommandError('battle inactive or peer offline')
        p=self.pending
        if not p or not integer(msg.get('input_id'),1,2**53-1) or msg['input_id']!=p['id']:
            raise CommandError('stale input request')
        if not self.valid_living_actor(observed,p):raise CommandError('dead actor or pre-death/transform input request')
        if p['choice'] is not None:raise CommandError('action already selected')
        kind,item,target=msg.get('kind'),msg.get('item'),msg.get('target')
        if kind not in ('skill','item','escape') or not integer(item,0 if kind=='escape' else 1,0 if kind=='escape' else 999999) or not integer(target,-1,63):
            raise CommandError('invalid action')
        if not any(row[0]==kind and row[1]==item and target in row[2] for row in p['options']):
            raise CommandError('action not offered by host')
        p['choice']=[kind,item,target]
        return True

    def finish(self,slot,msg,observed,online):
        if slot!=1:raise CommandError('only host may finish input')
        p=self.pending
        if not p or not integer(msg.get('input_id'),1,2**53-1) or msg['input_id']!=p['id']:
            raise CommandError('stale input request')
        accepted=msg.get('accepted')
        if type(accepted) is not bool:raise CommandError('invalid input result')
        if accepted and (p['choice'] is None or observed.state!='active' or online!={1,2} or not self.valid_living_actor(observed,p)):
            raise CommandError('no active confirmed guest action')
        self.pending=None
        return True

    def cancel(self):
        self.pending=None

    def page(self,msg):
        p=self.pending
        if not p or not integer(msg.get('input_id'),1,2**53-1) or msg['input_id']!=p['id']:
            raise CommandError('input request changed')
        cursor=msg.get('cursor',0);limit=msg.get('limit',PREVIEW_OPTIONS)
        if not integer(cursor,0,len(p['options'])) or not integer(limit,1,PREVIEW_OPTIONS):
            raise CommandError('invalid input page')
        options=p['options'][cursor:cursor+limit]
        following=cursor+len(options)
        return {'type':'battle_options','input_id':p['id'],'options':[[r[0],r[1],list(r[2])]+r[3:] for r in options],
                'next_cursor':following if following<len(p['options']) else None}

    def snapshot(self,online):
        if self.pending is None:return None
        p=self.pending
        snapshot={'id':p['id'],'actor':p['actor'],
                  'options':[[r[0],r[1],list(r[2])]+r[3:] for r in p['options'][:PREVIEW_OPTIONS]],
                  'option_count':len(p['options']),
                  'choice':list(p['choice']) if p['choice'] is not None else None,
                  'paused':online!={1,2}}
        if 'roster_seq' in p:snapshot['roster_seq']=p['roster_seq']
        return snapshot

def encode_input(snapshot,status,player_id):
    if status not in ('connecting','online','offline') or not integer(player_id,0,2):
        raise ValueError('bad input status')
    p=(snapshot or {}).get('battle_input')
    if status!='online' or p is None:
        return f'BS2INPUT1\t{status}\t{player_id}\t0\t0\tidle\t0\n'
    if not integer(p.get('id'),1,2**53-1) or not integer(p.get('actor'),1,999999) or type(p.get('paused')) is not bool:
        raise ValueError('bad input snapshot')
    rows=[f"BS2INPUT1\t{status}\t{player_id}\t{p['id']}\t{p['actor']}\t{'selected' if p['choice'] is not None else 'waiting'}\t{int(p['paused'])}"]
    if 'roster_seq' in p:
        if not integer(p['roster_seq'],1,2**53-1):raise ValueError('bad input roster sequence')
        rows.append(f"T\t{p['roster_seq']}")
    for row in p['options']:
        k,i,t=row[:3]
        line=f'O\t{k}\t{i}\t'+','.join(map(str,t))
        if len(row)==4:line+='\t'+str(row[3])
        rows.append(line)
    if p['choice'] is not None:
        k,i,t=p['choice']
        rows.append(f'S\t{k}\t{i}\t{t}')
    return '\n'.join(rows)+'\n'
