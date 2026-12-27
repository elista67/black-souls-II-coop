"""Bounded numeric battle status snapshots for a guest observer UI."""
from protocol import integer
from gameplay import CommandError

MAX_ACTORS=4
MAX_ENEMIES=8
MAX_STAT=999999999
# Each row: [database_id, battle_index, hp, max_hp, mp, max_mp, tp, ap_permille]
def validate_stats(stats):
    if not isinstance(stats,dict) or set(stats)!={'actors','enemies'}:
        raise CommandError('invalid battle stats shape')
    result={}
    for side,limit in (('actors',MAX_ACTORS),('enemies',MAX_ENEMIES)):
        rows=stats[side]
        if not isinstance(rows,list) or len(rows)>limit:
            raise CommandError('invalid battler count')
        clean=[];seen=set()
        for row in rows:
            if not isinstance(row,list) or len(row)!=8:
                raise CommandError('invalid battler stats row')
            ident,index,hp,mhp,mp,mmp,tp,ap=row
            if not integer(ident,1,999999) or not integer(index,0,63) or index in seen:
                raise CommandError('invalid battler identity')
            if not integer(mhp,1,MAX_STAT) or not integer(hp,0,mhp):
                raise CommandError('invalid HP')
            if not integer(mmp,0,MAX_STAT) or not integer(mp,0,mmp):
                raise CommandError('invalid MP')
            if not integer(tp,0,100) or not integer(ap,0,1000):
                raise CommandError('invalid TP or normalized ATB')
            seen.add(index);clean.append(list(row))
        result[side]=sorted(clean,key=lambda r:r[1])
    return result

def encode_stats(stats,status,role,seq):
    if status not in ('connecting','online','offline') or not integer(role,0,2) or not integer(seq,0,2**53-1):
        raise ValueError('bad battle stats header')
    rows=[f'BS2STATS1\t{status}\t{role}\t{seq}']
    if status=='online' and stats is not None:
        clean=validate_stats(stats)
        for side,tag in (('actors','A'),('enemies','E')):
            for row in clean[side]:rows.append(tag+'\t'+'\t'.join(map(str,row)))
    return '\n'.join(rows)+'\n'
