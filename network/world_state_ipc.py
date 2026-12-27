"""Small ASCII world snapshot for RGSS3; no JSON library required in Ruby."""
from gameplay import key_ok, MAX_FLAGS
from protocol import integer

def encode_world(snapshot,status,player_id):
    if status not in ('connecting','online','offline'):
        raise ValueError('bad world status')
    if not integer(player_id,0,2):
        raise ValueError('bad player ID')
    world=(snapshot or {}).get('world')
    revision=world.get('revision',-1) if isinstance(world,dict) else -1
    if not integer(revision,-1,2**53-1):
        raise ValueError('bad world revision')
    rows=[f'BS2WORLD1\t{status}\t{player_id}\t{revision}']
    if status=='online' and isinstance(world,dict):
        flags=world.get('flags')
        if not isinstance(flags,dict) or len(flags)>MAX_FLAGS:
            raise ValueError('bad world flags')
        for key,value in sorted(flags.items()):
            if not key_ok(key) or type(value) is not bool:
                raise ValueError('bad world flag')
            rows.append(f'F\t{key}\t{int(value)}')
    return '\n'.join(rows)+'\n'
