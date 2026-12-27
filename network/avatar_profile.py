"""Minimal validated player avatar metadata; no assets or external paths."""
from gameplay import CommandError
from protocol import integer

MAX_TEXT_BYTES=40

def safe_text(value,graphic=False):
    if not isinstance(value,str) or len(value.encode('utf-8'))>MAX_TEXT_BYTES or (value and not value.isprintable()):
        raise CommandError('invalid avatar text')
    if graphic and any(c in value for c in ('/','\\',':','\0','..')):
        raise CommandError('graphic must be a local character basename')
    return value

def validate_avatar(data):
    if not isinstance(data,dict) or set(data)!={'actor','class_id','level','name','graphic','index'}:
        raise CommandError('invalid avatar shape')
    if not integer(data['actor'],1,999999) or not integer(data['class_id'],1,999999) or not integer(data['level'],1,999) or not integer(data['index'],0,7):
        raise CommandError('invalid avatar number')
    return {'actor':data['actor'],'class_id':data['class_id'],'level':data['level'],
            'name':safe_text(data['name']),'graphic':safe_text(data['graphic'],True),'index':data['index']}

def read_avatar(path):
    try:
        with path.open('rb') as f:raw=f.read(301)
        if len(raw)>300 or not raw.endswith(b'\n'):return None
        header,a,c,l,n,g,i=raw[:-1].decode('ascii').split('\t')
        if header!='BS2AVATAR1':return None
        value={'actor':int(a),'class_id':int(c),'level':int(l),'name':bytes.fromhex(n).decode('utf-8'),'graphic':bytes.fromhex(g).decode('utf-8'),'index':int(i)}
        return validate_avatar(value)
    except (OSError,ValueError,UnicodeError,CommandError):
        return None

def encode_avatars(snapshot,status,role):
    if status not in ('connecting','online','offline') or not integer(role,0,2):
        raise ValueError('bad avatar header')
    lines=[f'BS2AVATARS1\t{status}\t{role}']
    if status=='online':
        for p in (snapshot or {}).get('players',[]):
            if not p.get('online') or p.get('avatar') is None:continue
            a=validate_avatar(p['avatar'])
            lines.append('\t'.join(map(str,(p['id'],a['actor'],a['class_id'],a['level'],a['name'].encode('utf-8').hex(),a['graphic'].encode('utf-8').hex(),a['index']))))
    return '\n'.join(lines)+'\n'
