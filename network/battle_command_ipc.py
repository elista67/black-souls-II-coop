"""Strict file-command grammar for real battle observation and guest input."""
import re
from battle_input_queue import MAX_OPTIONS,MAX_TARGETS

def number(value):
    if not re.fullmatch(r'-?[0-9]{1,16}',value):raise ValueError('bad integer')
    return int(value)

def parse_options(encoded):
    parts=encoded.split(';')
    if not 1<=len(parts)<=MAX_OPTIONS:raise ValueError('bad option count')
    result=[]
    for part in parts:
        fields=part.split(':')
        if len(fields) not in (3,4):raise ValueError('bad option shape')
        kind,item,targets=fields[:3]
        selected=targets.split(',')
        if not 1<=len(selected)<=MAX_TARGETS:raise ValueError('bad target count')
        if kind not in ('skill','item','escape'):raise ValueError('bad item kind')
        row=[kind,number(item),[number(t) for t in selected]]
        if len(fields)==4:
            if kind!='item':raise ValueError('skill quantity is invalid')
            row.append(number(fields[3]))
        result.append(row)
    return result

def stat_rows(encoded):
    if encoded=='-':return []
    rows=encoded.split('|')
    if len(rows)>8:raise ValueError('too many stat rows')
    result=[]
    for row in rows:
        fields=row.split(',')
        if len(fields)!=8:raise ValueError('bad stat row')
        result.append([number(x) for x in fields])
    return result

def parse_battle_command(kind,args):
    try:
        if kind=='battle_observe':
            if len(args)==3 and args[1]=='start':
                return {'seq':number(args[0]),'event':'start','troop':number(args[2])}
            if len(args)==7 and args[1]=='start':
                return {'seq':number(args[0]),'event':'start','troop':number(args[2]),'location':[number(v) for v in args[3:6]],'guest_actor':number(args[6])}
            if len(args)==8 and args[1]=='start' and args[7] in ('0','1'):
                return {'seq':number(args[0]),'event':'start','troop':number(args[2]),'location':[number(v) for v in args[3:6]],'guest_actor':number(args[6]),'host_left':args[7]=='1'}
            if len(args)==9 and args[1]=='start' and args[7] in ('0','1'):
                return {'seq':number(args[0]),'event':'start','troop':number(args[2]),'location':[number(v) for v in args[3:6]],'guest_actor':number(args[6]),'host_left':args[7]=='1','transform_event':number(args[8])}
            if len(args)==5 and args[1]=='transform':
                return {'seq':number(args[0]),'event':'transform','index':number(args[2]),'from_enemy':number(args[3]),'to_enemy':number(args[4])}
            if len(args)==2 and args[1] in ('host_leave','host_join'):return {'seq':number(args[0]),'event':args[1]}
            if len(args)==3 and args[1] in ('join','leave','escape_failed','defeat_proof'):
                return {'seq':number(args[0]),'event':args[1],'guest_actor':number(args[2])}
            if len(args)==5 and args[1]=='audio':
                return {'seq':number(args[0]),'event':'audio','name':bytes.fromhex(args[2]).decode('utf-8'),'volume':number(args[3]),'pitch':number(args[4])}
            if len(args)==5 and args[1]=='action' and args[2] in ('actor','enemy'):
                return {'seq':number(args[0]),'event':'action','side':args[2],'subject':number(args[3]),'item':number(args[4])}
            if len(args) in (4,5) and args[1]=='stats':
                result={'seq':number(args[0]),'event':'stats','stats':{'actors':stat_rows(args[2]),'enemies':stat_rows(args[3])}}
                if len(args)==5:result['icons']=args[4]
                return result
            if len(args)==3 and args[1]=='end':
                return {'seq':number(args[0]),'event':'end','result':number(args[2])}
        elif kind=='battle_input_open' and len(args)==3:
            return {'input_id':number(args[0]),'actor':number(args[1]),'options':parse_options(args[2])}
        elif kind=='battle_input_choose' and len(args)==4 and args[1] in ('skill','item','escape'):
            return {'input_id':number(args[0]),'kind':args[1],'item':number(args[2]),'target':number(args[3])}
        elif kind=='battle_input_finish' and len(args)==2 and args[1] in ('true','false'):
            return {'input_id':number(args[0]),'accepted':args[1]=='true'}
    except ValueError:
        pass
    return None

