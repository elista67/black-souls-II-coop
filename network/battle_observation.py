"""Host-authoritative observation of real-engine ATB events.
This mirrors reported events only; it does not calculate damage or control the game.
"""
from collections import deque
from gameplay import CommandError
from protocol import integer
from battle_stats import validate_stats

MAX_HISTORY=8

class BattleObservation:
    def __init__(self):
        self.seq=0
        self.state='idle'
        self.troop=0
        self.result=-1
        self.actions=deque(maxlen=MAX_HISTORY)
        self.stats=None

    def apply(self,msg):
        seq=msg.get('seq')
        if not integer(seq,1,2**53-1) or seq!=self.seq+1:
            raise CommandError('battle observation sequence mismatch')
        event=msg.get('event')
        if event=='start':
            if self.state=='active' or not integer(msg.get('troop'),1,999999):
                raise CommandError('invalid observed battle start')
            self.state='active'
            self.troop=msg['troop']
            self.result=-1
            self.actions.clear()
            self.stats=None
        elif event=='action':
            if self.state!='active' or msg.get('side') not in ('actor','enemy'):
                raise CommandError('invalid observed action')
            if not integer(msg.get('subject'),0,999999) or not integer(msg.get('item'),1,999999):
                raise CommandError('invalid observed actor or item')
            self.actions.append({'seq':seq,'side':msg['side'],'subject':msg['subject'],'item':msg['item']})
        elif event=='stats':
            if self.state!='active':raise CommandError('battle stats outside active observation')
            self.stats=validate_stats(msg.get('stats'))
        elif event=='end':
            if self.state!='active' or not integer(msg.get('result'),0,2):
                raise CommandError('invalid observed battle result')
            self.state='ended'
            self.result=msg['result']
        else:
            raise CommandError('unknown observed battle event')
        self.seq=seq
        return True

    def snapshot(self,online):
        return {'seq':self.seq,'state':self.state,'troop':self.troop,'result':self.result,
                'paused':self.state=='active' and 1 not in online,
                'actions':[dict(a) for a in self.actions], 'stats':self.stats}

def encode_observation(snapshot,status,player_id):
    if status not in ('connecting','online','offline') or not integer(player_id,0,2):
        raise ValueError('bad observation status')
    obs=(snapshot or {}).get('battle_observation')
    if not obs or status!='online':
        return f'BS2OBS1\t{status}\t{player_id}\t0\tidle\t0\t-1\t0\n'
    if not integer(obs.get('seq'),0,2**53-1) or obs.get('state') not in ('idle','active','ended'):
        raise ValueError('invalid observation header')
    if not integer(obs.get('troop'),0,999999) or not integer(obs.get('result'),-1,2) or type(obs.get('paused')) is not bool:
        raise ValueError('invalid observation metadata')
    rows=[f"BS2OBS1\t{status}\t{player_id}\t{obs['seq']}\t{obs['state']}\t{obs['troop']}\t{obs['result']}\t{int(obs['paused'])}"]
    actions=obs.get('actions')
    if not isinstance(actions,list) or len(actions)>MAX_HISTORY:
        raise ValueError('invalid action history')
    for a in actions:
        if not integer(a.get('seq'),1,obs['seq']) or a.get('side') not in ('actor','enemy') or not integer(a.get('subject'),0,999999) or not integer(a.get('item'),1,999999):
            raise ValueError('invalid action record')
        rows.append(f"A\t{a['seq']}\t{a['side']}\t{a['subject']}\t{a['item']}")
    return '\n'.join(rows)+'\n'

