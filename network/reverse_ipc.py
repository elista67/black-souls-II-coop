"""Separate typed reverse-lane IPC; never use legacy battle files."""
import re
from battle_command_ipc import number,parse_battle_command,stat_rows
from battle_observation import encode_observation
from battle_input_queue import encode_input
from battle_stats import encode_stats,validate_stats
from guest_bag import validate_bag
from guest_character import validate_character
from reverse_battle import validate_fidelity
from guest_bag_ipc import KEY as BAG_KINDS
from guest_character_ipc import KINDS,FIELDS,REV
from gameplay import CommandError
from protocol import integer,MAX_FRAME,SMALL_FRAME

PHASES=('unavailable','available','watching','offered','escrowed','permitted','joined','settlement_required','held','ended','committed','retired','escape_committed','escape_retired','owner_escape_reserved','owner_departed','owner_rejoin_permitted')
OUTCOMES=('none','denied','cancelled','expired','ended','disconnected','permit_timeout','lease_lost','settlement_required','committed','retired','escaped','owner_transition_timeout','owner_host_only_unproven_end')
BAG_CODES={v:k for k,v in BAG_KINDS.items()}

def bool_value(v):
    if v not in ('0','1'):raise ValueError('invalid boolean')
    return v=='1'

def parse_profile(fields,rows):
    equips=[];fidelity={}
    for row in rows:
        t,*v=row.split('\t')
        if t=='C':
            if len(v)!=3 or v[1] not in KINDS:raise ValueError('invalid reverse gear')
            equips.append([number(v[0]),KINDS[v[1]],number(v[2])])
            continue
        key={'P':'params','S':'skills','L':'learned','F':'flags'}.get(t)
        if key is None or key in fidelity:raise ValueError('duplicate or unknown fidelity row')
        fidelity[key]=list(map(number,v))
    flags=fidelity.pop('flags',[])
    if len(flags)!=3 or flags[2]!=1:raise ValueError('invalid reverse fidelity flags')
    fidelity.update(attack=flags[0],guard=flags[1],clean=True)
    char=validate_character(dict(zip(FIELDS,map(number,fields)),equips=equips))
    return dict(character=char,fidelity=validate_fidelity(fidelity,char))

def parse_result_profile(fields,rows,with_stats=False):
    equips=[];entries=[];stats=None
    for row in rows:
        t,*v=row.split('\t')
        if t=='C' and len(v)==3 and v[1] in KINDS:
            equips.append([number(v[0]),KINDS[v[1]],number(v[2])])
        elif t=='B' and len(v)==3 and v[0] in BAG_KINDS:
            entries.append([BAG_KINDS[v[0]],number(v[1]),number(v[2])])
        elif t=='T' and with_stats and len(v)==2 and stats is None:
            stats=validate_stats({'actors':stat_rows(v[0]),'enemies':stat_rows(v[1])})
        else:raise ValueError('invalid native result row')
    if with_stats and stats is None:raise ValueError('missing detached native roster')
    char=validate_character(dict(zip(FIELDS,map(number,fields[:7])),equips=equips))
    value={'character':char,'bag':validate_bag({'gold':number(fields[7]),'entries':entries})}
    if with_stats:value['stats']=stats
    return value

def read_reverse_command(path,parity_enabled=False,partial_death_enabled=False,owner_escape_enabled=False,item1_enabled=False,owner_terminal_enabled=False):
    partial_death_enabled=bool(parity_enabled and partial_death_enabled)
    owner_escape_enabled=bool(parity_enabled and owner_escape_enabled)
    owner_terminal_enabled=bool(owner_escape_enabled and owner_terminal_enabled)
    try:
        with path.open('rb') as f:raw=f.read(MAX_FRAME+1)
        if len(raw)>MAX_FRAME or not raw.endswith(b'\n'):return None
        header,*rows=raw.decode('ascii').splitlines();h=header.split('\t')
        if len(h)<3 or not re.fullmatch(r'[A-Za-z0-9]{1,32}',h[0]):return None
        ident,kind=h[:2];msg={'type':kind,'request_id':ident,'lease_id':number(h[2])}
        if kind=='reverse_observe' and not rows:
            if len(h)==10 and h[4]=='start':
                msg.update(seq=number(h[3]),event='start',troop=number(h[5]),
                           location=[number(v) for v in h[6:9]],owner_actor=number(h[9]))
            elif owner_terminal_enabled and len(h)==9 and h[4]=='host_only_defeat_proof' and h[8]=='1':
                msg.update(seq=number(h[3]),event='host_only_defeat_proof',host_actor=number(h[5]),
                           departure_id=number(h[6]),native_event=number(h[7]),native_death=True)
            elif owner_escape_enabled and len(h)==9 and h[4]=='host_only_victory_proof' and h[8]=='1':
                msg.update(seq=number(h[3]),event='host_only_victory_proof',host_actor=number(h[5]),
                           departure_id=number(h[6]),native_event=number(h[7]),native_victory=True)
            elif partial_death_enabled and len(h)==9 and h[4]=='partial_victory_proof' and h[8]=='1':
                msg.update(seq=number(h[3]),event='partial_victory_proof',host_actor=number(h[5]),
                           dead_actor=number(h[6]),native_event=number(h[7]),native_victory=True)
            elif parity_enabled and len(h)==8 and h[4]=='defeat_proof' and h[7]=='1':
                msg.update(seq=number(h[3]),event='defeat_proof',host_actor=number(h[5]),native_event=number(h[6]),native_death=True)
            else:
                value=parse_battle_command('battle_observe',h[3:])
                if not value or value['event'] not in ('stats','action','audio','end'):return None
                msg.update(value)
        elif kind=='reverse_offer' and len(h)==14:
            msg.update(observation_seq=number(h[3]),world_revision=number(h[4]),
                       host_safe=bool_value(h[5]),checkpoint_idle=bool_value(h[6]),
                       **parse_profile(h[7:],rows))
        elif kind=='reverse_offer_bag' and len(h)==5:
            entries=[]
            for row in rows:
                t,k,i,n=row.split('\t')
                if t!='B' or k not in BAG_KINDS:return None
                entries.append([BAG_KINDS[k],number(i),number(n)])
            msg.update(offer_id=number(h[3]),bag=validate_bag({'gold':number(h[4]),'entries':entries}))
        elif kind=='reverse_ready' and len(h) in (8,15):
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),accepted=bool_value(h[5]),
                       host_actor=number(h[6]),safe_boundary=bool_value(h[7]))
            if msg['accepted']:
                if len(h)!=15:return None
                msg.update(parse_profile(h[8:],rows))
            elif len(h)!=8 or rows:return None
        elif kind=='reverse_join_applied' and len(h)==7 and not rows:
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),host_actor=number(h[5]),
                       applied=bool_value(h[6]))
        elif kind in ('reverse_settle_host','reverse_settle_guest') and len(h) in (16,18):
            result=number(h[5])
            if result==0 and len(h)==16:pass
            elif parity_enabled and result==2 and len(h)==18 and h[16:]==['1','11']:
                msg.update(native_recovery=True,native_common_event=11)
            else:return None
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),result=result,
                       bag_revision=number(h[6]),character_revision=number(h[7]),**parse_result_profile(h[8:16],rows))
        elif partial_death_enabled and kind in ('reverse_partial_reward_host','reverse_partial_reward_guest','reverse_partial_death_finish'):
            if kind=='reverse_partial_death_finish':
                if len(h)!=19 or h[17:]!=['1','11']:return None
                msg.update(native_recovery=True,native_common_event=11)
            elif len(h)!=17:return None
            if h[6]!='0':return None
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),proof_seq=number(h[5]),result=0,
                       bag_revision=number(h[7]),character_revision=number(h[8]),**parse_result_profile(h[9:17],rows))
        elif owner_escape_enabled and kind=='reverse_owner_escape_intent' and len(h)==9 and not rows and h[6:]==['1','1','1']:
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),owner_actor=number(h[5]),
                       native_input=True,safe_boundary=True,can_escape=True)
        elif owner_escape_enabled and kind=='reverse_owner_escape_report' and len(h) in (9,17):
            if h[8]!='1':return None
            success=bool_value(h[7])
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),transition_id=number(h[5]),
                       owner_actor=number(h[6]),success=success,native_escape=True)
            if success:
                if len(h)!=17:return None
                msg.update(parse_result_profile(h[9:17],rows,with_stats=True))
            else:
                if len(h)!=9 or len(rows)!=1:return None
                t,*v=rows[0].split('\t')
                if t!='T' or len(v)!=2:return None
                msg['stats']=validate_stats({'actors':stat_rows(v[0]),'enemies':stat_rows(v[1])})
        elif owner_escape_enabled and kind=='reverse_owner_rejoin_prepare' and len(h)==16 and h[7]=='1':
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),departure_id=number(h[5]),
                       owner_actor=number(h[6]),safe_boundary=True,**parse_result_profile(h[8:16],rows))
        elif owner_escape_enabled and kind=='reverse_owner_rejoin_applied' and len(h)==9 and h[8]=='1' and len(rows)==1:
            t,*v=rows[0].split('\t')
            if t!='T' or len(v)!=2:return None
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),departure_id=number(h[5]),
                       transition_id=number(h[6]),owner_actor=number(h[7]),native_applied=True,
                       stats=validate_stats({'actors':stat_rows(v[0]),'enemies':stat_rows(v[1])}))
        elif owner_terminal_enabled and kind=='reverse_host_only_escape_report' and len(h)==11 and len(rows)==1:
            if h[9]!='1' or h[8]!=h[10]:return None
            success=bool_value(h[8]);t,*v=rows[0].split('\t')
            if t!='T' or len(v)!=2:return None
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),input_id=number(h[5]),
                       host_actor=number(h[6]),departure_id=number(h[7]),success=success,native_escape=True,native_abort=success,
                       stats=validate_stats({'actors':stat_rows(v[0]),'enemies':stat_rows(v[1])}))
        elif owner_escape_enabled and kind in ('reverse_host_only_finish','reverse_host_only_owner_confirm') and len(h) in (18,20):
            result=number(h[7])
            if result==0 and len(h)==18:pass
            elif owner_terminal_enabled and result==1 and len(h)==18:pass
            elif owner_terminal_enabled and result==2:
                if kind=='reverse_host_only_finish' and len(h)==20 and h[18:]==['1','11']:
                    msg.update(native_recovery=True,native_common_event=11)
                elif kind!='reverse_host_only_owner_confirm' or len(h)!=18:return None
            else:return None
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),proof_seq=number(h[5]),
                       departure_id=number(h[6]),result=result,bag_revision=number(h[8]),character_revision=number(h[9]),
                       **parse_result_profile(h[10:18],rows))
        elif parity_enabled and kind=='reverse_escape_report' and len(h) in (9,17):
            if h[8]!='1':return None
            success=bool_value(h[7])
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),input_id=number(h[5]),
                       host_actor=number(h[6]),success=success,native_escape=True)
            if success:
                if len(h)!=17:return None
                msg.update(parse_result_profile(h[9:17],rows,with_stats=True))
            elif len(h)!=9 or rows:return None
        elif parity_enabled and kind=='reverse_escape_ack' and len(h)==6 and not rows:
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),input_id=number(h[5]))
        elif kind=='reverse_settle_ack' and len(h)==7 and not rows:
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),
                       bag_revision=number(h[5]),character_revision=number(h[6]))
        elif kind=='reverse_cancel_offer' and len(h)==4 and not rows:
            msg.update(offer_id=number(h[3]))
        elif item1_enabled and kind=='reverse_item_used' and len(h)==20 and not rows and h[18:]==['1','1']:
            names=('offer_id','observation_seq','input_id','actor','item','target','old_qty','new_qty','action_seq','hp_before','hp_after','ap_before','ap_after','quick_count_before','quick_count_after')
            msg.update(dict(zip(names,map(number,h[3:18]))),native_item=True,native_quick=True)
        elif kind in ('reverse_input_open','reverse_input_choose','reverse_input_finish') and len(h)>=6 and not rows:
            value=parse_battle_command(kind.replace('reverse_','battle_',1),h[5:])
            if not value:return None
            if not parity_enabled and (value.get('kind')=='escape' or any(row[0]=='escape' for row in value.get('options',[]))):return None
            if not item1_enabled and (value.get('kind')=='item' or any(row[0]=='item' for row in value.get('options',[]))):return None
            msg.update(offer_id=number(h[3]),observation_seq=number(h[4]),**value)
        else:return None
        return msg
    except (OSError,ValueError,UnicodeError,KeyError,CommandError):return None

def _header(status,slot,data):
    if status not in ('connecting','online','offline') or not integer(slot,0,2):raise ValueError('bad reverse header')
    data=(data or {}) if status=='online' else {}
    lease,offer=data.get('lease_id',0),data.get('offer_id',0)
    if not integer(lease,0,2**53-1) or not integer(offer,0,2**53-1):raise ValueError('bad reverse lease')
    return data,lease,offer

def _rows(rows,limit=SMALL_FRAME):
    out='\n'.join('\t'.join(map(str,row)) if isinstance(row,list) else row for row in rows)+'\n'
    if len(out.encode('ascii'))>limit:raise ValueError('reverse IPC exceeds bound')
    return out

def encode_reverse_status(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    origin=data.get('origin',[0,0,0])
    phase=data.get('phase','unavailable');outcome=data.get('last_outcome','none')
    if phase not in PHASES or outcome not in OUTCOMES or len(origin)!=3:raise ValueError('bad reverse phase')
    return _rows([['BS2REVERSE1',status,slot,lease,phase,offer,2,1,data.get('owner_actor',0),
                   data.get('host_actor',0),origin[0],data.get('event_id',0),origin[1],origin[2],data.get('troop',0),
                   data.get('observation_seq',0),int(data.get('bag_ready',False)),int(data.get('paused',status!='online')),
                   data.get('last_offer_id',0),outcome]])

def encode_reverse_observation(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    obs=data.get('observation')
    if obs is not None:
        obs=dict(obs)
        if 'host_actor' in obs:obs['guest_actor']=obs.pop('host_actor')
    lines=encode_observation({'battle_observation':obs},status,slot).splitlines()
    h=lines[0].split('\t')
    return _rows([['BS2REVOBS1',status,slot,lease,offer]+h[3:]]+lines[1:])

def encode_reverse_stats(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    obs=data.get('observation') or {}
    lines=encode_stats(obs.get('stats'),status,slot,obs.get('seq',0),obs.get('icons')).splitlines()
    return _rows([['BS2REVSTATS1',status,slot,lease,offer,obs.get('seq',0)]]+lines[1:])

def encode_reverse_input(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    lines=encode_input({'battle_input':data.get('input')},status,slot).splitlines()
    h=lines[0].split('\t')
    return _rows([['BS2REVINPUT1',status,slot,lease,offer,data.get('observation_seq',0)]+h[3:]]+lines[1:])

def encode_reverse_bag(status,slot,data=None):
    data,lease,offer=_header(status,slot,data);bag=data.get('bag')
    bag=validate_bag(bag) if bag is not None else {'gold':0,'entries':[]}
    return _rows([['BS2REVBAG1',status,slot,lease,offer,bag['gold']]]+
                 [[BAG_CODES[k],i,n] for k,i,n in bag['entries']],MAX_FRAME)

def encode_reverse_character(status,slot,data=None):
    data,lease,offer=_header(status,slot,data);char=data.get('character')
    if char is None:return _rows([['BS2REVCHAR1',status,slot,lease,offer]+[0]*len(FIELDS)])
    char=validate_character(char);fidelity=validate_fidelity(data.get('fidelity'),char)
    return _rows([['BS2REVCHAR1',status,slot,lease,offer]+[char[k] for k in FIELDS]]+
                 [['C',i,REV[k],v] for i,k,v in char['equips']]+
                 [['P']+fidelity['params'],['S']+fidelity['skills'],['L']+fidelity['learned'],
                  ['F',fidelity['attack'],fidelity['guard'],1]])
def encode_reverse_settlement(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    phase=data.get('phase','unavailable')
    if phase not in PHASES:raise ValueError('bad settlement phase')
    return _rows([['BS2REVSET1',status,slot,lease,offer,data.get('observation_seq',0),phase,
                   *[int(data.get(k,False)) for k in ('host_staged','guest_staged','host_ack','guest_ack')],
                   data.get('bag_revision',0),data.get('character_revision',0)]])

def encode_reverse_result(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    char=data.get('character');bag=data.get('bag')
    if char is None or bag is None:
        return _rows([['BS2REVRESULT1',status,slot,lease,offer,0,-1,0,0,0]+[0]*8])
    char=validate_character(char);bag=validate_bag(bag)
    if not integer(data.get('result'),0,2):raise ValueError('bad native result')
    return _rows([['BS2REVRESULT1',status,slot,lease,offer,data['observation_seq'],data['result'],
                  data['participant_slot'],data['bag_revision'],data['character_revision']]+
                  [char[k] for k in FIELDS]+[bag['gold']]]+
                 [['C',i,REV[k],v] for i,k,v in char['equips']]+
                 [['B',BAG_CODES[k],i,n] for k,i,n in bag['entries']],MAX_FRAME)


def encode_reverse_parity(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    result=data.get('settlement_result',-1)
    if type(data.get('enabled',False)) is not bool or not integer(result,-1,2):raise ValueError('bad reverse parity status')
    proof=data.get('defeat_proof_seq',0)
    attempt=data.get('escape_attempt') or {}
    if attempt.get('host_only'):attempt={} # separate host-only terminal companion
    escaped=data.get('escape_result') or {}
    last=data.get('last_escape') or {}
    keys=('lease_id','offer_id','observation_seq','input_id')
    extra=[proof,*[attempt.get(k,0) for k in ('input_id','actor','seq')],
           *[escaped.get(k,0) for k in keys],*[last.get(k,0) for k in keys]]
    if any(not integer(v,0,2**53-1) for v in extra):raise ValueError('bad reverse parity metadata')
    return _rows([['BS2REVPAR1',status,slot,int(data.get('enabled',False)),lease,offer,result]+extra])

def encode_reverse_escape_result(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    char=data.get('character');bag=data.get('bag')
    if char is None or bag is None:
        return _rows([['BS2REVESC1',status,slot,lease,offer,0,0,-1,0]+[0]*8])
    if not integer(data.get('result'),1,1) or not integer(data.get('participant_slot'),1,1) or not all(integer(data.get(k),1,2**53-1) for k in ('observation_seq','input_id')):
        raise ValueError('bad reverse escape result metadata')
    char=validate_character(char);bag=validate_bag(bag)
    return _rows([['BS2REVESC1',status,slot,lease,offer,data['observation_seq'],data['input_id'],1,1]+
                  [char[k] for k in FIELDS]+[bag['gold']]]+
                 [['C',i,REV[k],v] for i,k,v in char['equips']]+
                 [['B',BAG_CODES[k],i,n] for k,i,n in bag['entries']],MAX_FRAME)


def encode_reverse_partial(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    phase=data.get('phase','unavailable')
    enabled=data.get('enabled',False)
    flags=[data.get(k,False) for k in ('host_reward_staged','guest_reward_staged','death_staged')]
    numbers=[data.get(k,0) for k in ('observation_seq','dead_slot','dead_actor','proof_seq','bag_revision','character_revision')]
    if phase not in PHASES or type(enabled) is not bool or any(type(v) is not bool for v in flags) or any(not integer(v,0,2**53-1) for v in numbers) or numbers[1] not in (0,1,2):
        raise ValueError('bad reverse partial status')
    seq,dead_slot,dead_actor,proof,br,cr=numbers
    return _rows([['BS2REVPART1',status,slot,int(enabled),lease,offer,seq,phase,dead_slot,dead_actor,proof,
                   *[int(v) for v in flags],br,cr]])

def encode_reverse_partial_reward(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    char=data.get('character');bag=data.get('bag')
    if char is None or bag is None:
        return _rows([['BS2REVPREWARD1',status,slot,lease,offer,0,0,0,0,0]+[0]*8])
    if not integer(data.get('participant_slot'),1,2) or not all(integer(data.get(k),1,2**53-1) for k in
            ('observation_seq','proof_seq','bag_revision','character_revision')):
        raise ValueError('bad reverse partial reward metadata')
    char=validate_character(char);bag=validate_bag(bag)
    if char['hp']!=1:raise ValueError('partial dead intermediate must be 1HP')
    return _rows([['BS2REVPREWARD1',status,slot,lease,offer,data['observation_seq'],data['proof_seq'],
                  data['participant_slot'],data['bag_revision'],data['character_revision']]+
                  [char[k] for k in FIELDS]+[bag['gold']]]+
                 [['C',i,REV[k],v] for i,k,v in char['equips']]+
                 [['B',BAG_CODES[k],i,n] for k,i,n in bag['entries']],MAX_FRAME)


def encode_reverse_owner(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    phase=data.get('phase','unavailable')
    kind=data.get('transition_kind','none');outcome=data.get('last_transition_outcome','none')
    if phase not in PHASES or kind not in ('none','escape','rejoin') or outcome not in ('none','failed','escaped','rejoined'):
        raise ValueError('bad reverse owner phase')
    return _rows([['BS2REVOWNER1',status,slot,int(data.get('enabled',False)),lease,offer,
                   data.get('observation_seq',0),phase,int(data.get('owner_present',False)),
                   data.get('transition_id',0),kind,data.get('departure_id',0),int(data.get('outside_seen',False)),
                   data.get('position_seq',0),data.get('last_transition_id',0),outcome,data.get('host_only_proof_seq',0),
                   int(data.get('host_only',False)),int(data.get('host_staged',False)),int(data.get('guest_staged',False))]])


def encode_reverse_item_status(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    keys=('observation_seq','item_revision','pending_input_id','last_input_id','last_action_seq')
    vals=[data.get(k,0) for k in keys]
    if not all(integer(v,0,2**53-1) for v in vals):raise ValueError('bad item status')
    return _rows([['BS2REVITEM1',status,slot,lease,offer]+vals])

def encode_reverse_current_bag(status,slot,data=None):
    data,lease,offer=_header(status,slot,data);bag=data.get('bag')
    bag=validate_bag(bag) if bag is not None else {'gold':0,'entries':[]}
    rev=data.get('item_revision',0)
    if not integer(rev,0,2**53-1):raise ValueError('bad item ledger revision')
    return _rows([['BS2REVCURRENT1',status,slot,lease,offer,rev,bag['gold']]]+
                 [[BAG_CODES[k],i,n] for k,i,n in bag['entries']],MAX_FRAME)



def encode_reverse_owner_terminal(status,slot,data=None):
    data,lease,offer=_header(status,slot,data)
    phase=data.get('phase','unavailable');result=data.get('host_only_result',-1)
    last=data.get('host_only_escape_last') or {}
    nums=[data.get('observation_seq',0),data.get('host_only_escape_pending',0),
          last.get('proof_seq',0),last.get('input_id',0),last.get('departure_id',0)]
    if (phase not in PHASES or type(data.get('terminal_enabled',False)) is not bool or not integer(result,-1,2) or
            not all(integer(v,0,2**53-1) for v in nums) or last and type(last.get('success')) is not bool):
        raise ValueError('bad host-only terminal status')
    return _rows([['BS2REVTERM1',status,slot,int(data.get('terminal_enabled',False)),lease,offer,
                  nums[0],phase,result,*nums[1:],int(last['success']) if last else -1]])
