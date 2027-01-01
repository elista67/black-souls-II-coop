"""Local-only cooperative checkpoint repository. Never unmarshals engine data."""
import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path
from protocol import integer
from world_progress_store import ProgressStore,MAX_PATCH
from guest_bag import validate_bag
from guest_character import validate_character
from story_progress_rules import STORY_RULES,LEGACY_STORY_RULES,PICKUP_STORY_RULES,PRE_NPC_STORY_RULES,PRE_MAP101_STORY_RULES,PRE_STAGED_REWARD_STORY_RULES,PRE_CHOICE_REWARD_STORY_RULES,PRE_BONFIRE_STORY_RULES,PRE_BONFIRE37_STORY_RULES,PRE_BONFIRE53_STORY_RULES,story_rules
from expanded_progress_rules import LEGACY_BUILD_PROFILE,FULL_BUILD_PROFILE,validate_build_profile
from checkpoint_binding import require_full_binding,full_checkpoint_basename,FULL_CHECKPOINT_SCHEMA,FULL_ENGINE_MARKER,FULL_NATIVE_META
GEN=re.compile(r'coop-[0-9]{14}-[0-9]{8}\Z')
MAX_ENGINE=16*1024*1024
MAX_META=128*1024

class CheckpointError(ValueError):pass
class CheckpointVersionError(CheckpointError):pass
class CheckpointPathError(CheckpointError):pass

def reject_reparse(path):
    """Reject symlinks/junctions, including a dangling or internal link."""
    try:info=Path(path).lstat()
    except FileNotFoundError:return
    if (stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0) or
            (stat.S_ISREG(info.st_mode) and getattr(info,'st_nlink',1)>1)):
        raise CheckpointPathError('unsafe checkpoint path')

def checkpoint_local_drive(anchor):
    if os.name!='nt':return True
    # The same documented Windows drive-type query as connection diagnostics;
    # never inspect contents of a mapped remote or unavailable drive.
    import ctypes
    query=ctypes.WinDLL('kernel32',use_last_error=True).GetDriveTypeW
    query.argtypes=(ctypes.c_wchar_p,);query.restype=ctypes.c_uint
    return query(anchor) in (2,3,5,6)

def checkpoint_local_path(value):
    """Check lexical path components before resolving; never follow UNC or reparse links."""
    raw=Path(os.path.abspath(os.fspath(value)))
    if raw.drive.startswith('\\\\'):raise CheckpointPathError('unsafe checkpoint path')
    if not checkpoint_local_drive(raw.anchor):raise CheckpointPathError('unsafe checkpoint path')
    for component in (*reversed(raw.parents),raw):reject_reparse(component)
    return raw.resolve()

def checkpoint_directory(work,build_profile=LEGACY_BUILD_PROFILE,build_binding=None):
    profile=validate_build_profile(build_profile)
    if profile==FULL_BUILD_PROFILE:return Path(work)/full_checkpoint_basename(build_binding)
    if build_binding is not None:raise CheckpointVersionError("legacy checkpoint cannot use full binding")
    return Path(work)/"checkpoints"

class CheckpointRepository:
    def __init__(self,root,rules,*,create=True,build_profile=LEGACY_BUILD_PROFILE,build_binding=None):
        self.root=checkpoint_local_path(root)
        self.rules=ProgressStore(rules).rules
        self.build_profile=validate_build_profile(build_profile);self.build_binding=build_binding
        self.full=self.build_profile==FULL_BUILD_PROFILE
        if self.full:
            try:require_full_binding(self.build_profile,build_binding)
            except ValueError as exc:raise CheckpointVersionError("verified full checkpoint profile binding required") from exc
            if self.root.name!=full_checkpoint_basename(build_binding) or self.rules!=story_rules(self.build_profile):
                raise CheckpointVersionError("full checkpoint directory or rules mismatch")
        elif self.root.name in ("checkpoints-full_1_4","checkpoints-full_1_4-reverse") or build_binding is not None or "ss.37.37.D" in self.rules:
            raise CheckpointVersionError("full checkpoint cannot use legacy repository")
        self.read_only=not create
        if self.root.exists() and not self.root.is_dir():raise CheckpointPathError('checkpoint repository is not a directory')
        if create:self.root.mkdir(parents=True,exist_ok=True)
    def path(self,gen,suffix):
        if not isinstance(gen,str) or not GEN.fullmatch(gen):raise CheckpointError('invalid generation')
        if suffix not in ('.json','.tsv','.rvdata2'):raise CheckpointPathError('invalid checkpoint member')
        if checkpoint_local_path(self.root)!=self.root:raise CheckpointPathError('checkpoint repository changed')
        p=self.root/(gen+suffix)
        reject_reparse(p)
        if p.resolve().parent!=self.root:raise CheckpointPathError('checkpoint outside repository')
        if p.exists() and not p.is_file():raise CheckpointPathError('checkpoint member is not a regular file')
        return p
    def read_meta(self,gen,allow_legacy=False):
        try:
            with self.path(gen,'.tsv').open('rb') as f:raw=f.read(MAX_META+1)
            if len(raw)>MAX_META or not raw.endswith(b'\n'):raise CheckpointError('bad metadata size')
            h,*rows=raw.decode('ascii').splitlines()
            fields=h.split('\t')
            if self.full:
                expected=[FULL_NATIVE_META,gen,*self.build_binding.header_fields]
                if len(fields)!=11 or fields[:6]!=expected:raise CheckpointVersionError('full checkpoint metadata profile mismatch')
                position_fields=fields[6:]
            else:
                if fields and fields[0]==FULL_NATIVE_META:raise CheckpointVersionError('full checkpoint cannot load on legacy')
                if len(fields)!=7 or fields[:2]!=['BS2CHECKPOINT1',gen]:raise CheckpointError('bad metadata header')
                position_fields=fields[2:]
            m,x,y,guest,revision=map(int,position_fields)
            if not integer(m,1,999999) or not all(integer(v,0,99999) for v in (x,y)) or not integer(guest,1,999999) or not integer(revision,-1,2**53-1):
                raise CheckpointError('bad checkpoint position or guest')
            values={};bag_gold=None;bag_entries=[];char_values=None;char_equips=[]
            for row in rows:
                parts=row.split('\t')
                if len(parts)==8 and parts[0]=='P':
                    if char_values is not None:raise CheckpointError('duplicate guest character')
                    char_values=dict(zip(('template','class_id','level','exp','hp','mp','tp'),map(int,parts[1:])))
                    continue
                if len(parts)==4 and parts[0]=='E':
                    char_equips.append([int(parts[1]),parts[2],int(parts[3])]);continue
                if len(parts)==2 and parts[0]=='G':
                    if bag_gold is not None:raise CheckpointError('duplicate guest gold')
                    bag_gold=int(parts[1]);continue
                if len(parts)==4 and parts[0]=='B':
                    bag_entries.append([parts[1],int(parts[2]),int(parts[3])]);continue
                if len(parts)!=3:raise CheckpointError('bad metadata row')
                kind,k,v=parts
                if k not in self.rules or k in values:raise CheckpointError('unexpected or duplicate key')
                if kind=='F' and self.rules[k]=='bool' and v in ('0','1'):values[k]=v=='1'
                elif kind=='V' and self.rules[k]=='int' and integer(int(v),-1000000000,1000000000):values[k]=int(v)
                else:raise CheckpointError('bad world value')
            if set(values)!=set(self.rules):
                if not (not self.full and allow_legacy and self.rules==STORY_RULES and set(values) in (set(LEGACY_STORY_RULES),set(PICKUP_STORY_RULES),set(PRE_NPC_STORY_RULES),set(PRE_MAP101_STORY_RULES),set(PRE_STAGED_REWARD_STORY_RULES),set(PRE_CHOICE_REWARD_STORY_RULES),set(PRE_BONFIRE_STORY_RULES),set(PRE_BONFIRE37_STORY_RULES),set(PRE_BONFIRE53_STORY_RULES))):
                    raise CheckpointError('incomplete world snapshot')
            result={'map_id':m,'x':x,'y':y,'guest_actor':guest,'world_revision':revision,'world':values}
            if self.full:result.update(self.build_binding.manifest_fields,metadata_sha256=hashlib.sha256(raw).hexdigest())
            if bag_gold is not None:result['guest_bag']=validate_bag({'gold':bag_gold,'entries':bag_entries})
            elif bag_entries:raise CheckpointError('guest inventory missing gold')
            if char_values is not None:result['guest_character']=validate_character(dict(char_values,equips=char_equips))
            elif char_equips:raise CheckpointError('guest equipment missing character')
            return result
        except (OSError,UnicodeError,ValueError) as e:
            if isinstance(e,CheckpointError):raise
            raise CheckpointError('metadata unreadable') from e
    def digest(self,gen):
        p=self.path(gen,'.rvdata2');h=hashlib.sha256();n=0
        try:
            with p.open('rb') as f:
                # Verify the profile before accepting opaque engine bytes; no
                # parsing of Marshal or data chosen only by filename/JSON.
                if self.full:
                    header=self.build_binding.engine_header
                    prefix=f.read(len(header)+2)
                    if prefix!=header+b'\x04\x08':raise CheckpointVersionError('full checkpoint engine envelope mismatch')
                    if f.read(1)==b'':raise CheckpointError('empty full checkpoint payload')
                elif f.read(len(FULL_ENGINE_MARKER))==FULL_ENGINE_MARKER:
                    raise CheckpointVersionError('full checkpoint engine cannot load on legacy')
                f.seek(0)
                while chunk:=f.read(65536):
                    n+=len(chunk)
                    if n>MAX_ENGINE:raise CheckpointError('engine file too large')
                    h.update(chunk)
            if n==0:raise CheckpointError('empty engine file')
            return h.hexdigest(),n
        except OSError as e:raise CheckpointError('engine file unreadable') from e
    def commit(self,gen):
        if self.read_only:raise CheckpointError('read-only checkpoint repository')
        meta=self.read_meta(gen);digest,size=self.digest(gen)
        value={'schema':FULL_CHECKPOINT_SCHEMA if self.full else 1,'generation':gen,'engine_sha256':digest,'engine_size':size,**meta}
        final=self.path(gen,'.json')
        if final.exists():
            if self.load(gen)==value:return value
            raise CheckpointError('generation already committed')
        temp=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.root,prefix=gen+'.',suffix='.tmp',delete=False) as f:
                temp=Path(f.name)
                json.dump(value,f,ensure_ascii=True,allow_nan=False,sort_keys=True)
                f.write('\n');f.flush();os.fsync(f.fileno())
            os.replace(temp,final)
        finally:
            if temp is not None and temp.exists():temp.unlink()
        return value
    def load(self,gen):
        try:
            with self.path(gen,'.json').open('rb') as f:raw=f.read(MAX_META+1)
            if len(raw)>MAX_META:raise CheckpointError('manifest too large')
            def unique_object(pairs):
                out={}
                for key,val in pairs:
                    if key in out:raise CheckpointError('duplicate manifest key')
                    out[key]=val
                return out
            value=json.loads(raw,object_pairs_hook=unique_object)
            schema=FULL_CHECKPOINT_SCHEMA if self.full else 1
            if not isinstance(value,dict) or type(value.get('schema')) is not int:
                raise CheckpointError('invalid manifest schema type')
            if value['schema']!=schema:
                raise CheckpointVersionError('unsupported checkpoint version/profile')
            if self.full and any(value.get(k)!=v for k,v in self.build_binding.manifest_fields.items()):
                raise CheckpointVersionError('full checkpoint manifest profile mismatch')
            meta=self.read_meta(gen,allow_legacy=not self.full);digest,size=self.digest(gen)
            expected={'schema':schema,'generation':gen,'engine_sha256':digest,'engine_size':size,**meta}
            if value!=expected:raise CheckpointError('checkpoint integrity mismatch')
            return expected
        except (OSError,UnicodeError,ValueError,TypeError,AttributeError) as e:
            if isinstance(e,CheckpointError):raise
            raise CheckpointError('manifest unreadable') from e
    def latest(self):
        gens=sorted(p.stem for p in self.root.glob('coop-*.json') if GEN.fullmatch(p.stem))
        if not gens:raise CheckpointError('no committed checkpoint')
        return self.load(gens[-1])
    def seed(self,store,gen):
        if store.rules!=self.rules or store.revision!=0 or store.values:raise CheckpointError('fresh matching store required')
        data=self.load(gen);rows=[[k,v] for k,v in sorted(data['world'].items())]
        for i in range(0,len(rows),MAX_PATCH):store.patch(store.revision,rows[i:i+MAX_PATCH])
        return data
