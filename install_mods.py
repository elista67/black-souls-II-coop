"""Install or update only this mod in a compatible, closed, user-owned game copy."""
import argparse,hashlib,json,os,re,shutil,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'network'))
from portable_session import game_fingerprint
from process_guard import guard_operation
from archive_profile import LEGACY_17,bind_install_manifest
VERSION='0.55-alpha'
NAME=re.compile(r'bs2_coop_[a-z_]+\Z')

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def safe_path(parent,name):
    p=parent/name
    if p.is_symlink() or p.resolve().parent!=parent:raise ValueError(f'Unsafe path: {name}')
    return p

def atomic(path,data):
    fd,temp=tempfile.mkstemp(prefix='.bs2-coop-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)

def install(game,role,update=False,verify=game_fingerprint):
    with guard_operation(game):
        return _install(game,role,update,verify)

def _install(game,role,update=False,verify=game_fingerprint):
    game=Path(game).resolve()
    if not (game/'Game.exe').is_file():raise ValueError('Game.exe missing')
    verify(game)
    if role not in ('host','guest'):raise ValueError('Invalid role')
    mods=safe_path(game,'Mods')
    package=ROOT/role/'Mods';sources={f.parent.name:f for f in package.glob('bs2_coop_*/main.rb')}
    if not sources or not all(NAME.fullmatch(k) for k in sources):raise ValueError('Incomplete install package')
    manifest=safe_path(mods,'.bs2-coop-install.json')
    old=None;files={}
    if manifest.exists():
        old=json.loads(manifest.read_text(encoding='utf-8'))
        if old.get('role')!=role:raise ValueError('Role mismatch; use a different game copy')
        bind_install_manifest(old,LEGACY_17,role)
        files=old.get('files')
        if not isinstance(files,dict) or not all(NAME.fullmatch(k) and isinstance(v,str) and re.fullmatch(r'[0-9a-f]{64}',v) for k,v in files.items()):raise ValueError('Invalid existing manifest')
        if set(files)-set(sources):raise ValueError('Existing release contains removed modules; back up manually before installing')
    existing={p.name for p in mods.glob('bs2_coop_*')} if mods.exists() else set()
    if existing-set(files):raise ValueError('Unmanaged co-op mods already exist; use a clean copy or back them up manually')
    planned={}
    for name,source in sources.items():
        target=safe_path(safe_path(mods,name),'main.rb');data=source.read_bytes()
        if name in files and (not target.is_file() or sha(target)!=files[name]):raise ValueError('Locally modified module; no files changed: '+name)
        planned[name]=(target,data)
    hashes={k:hashlib.sha256(v[1]).hexdigest() for k,v in planned.items()}
    new_manifest={'version':VERSION,'role':role,'files':hashes}
    if old and 'archive_profile' in old:new_manifest['archive_profile']=old['archive_profile']
    if old and hashes==files:
        if update and old.get('version')!=VERSION:
            atomic(manifest,(json.dumps(new_manifest,sort_keys=True,indent=2)+'\n').encode())
            return f'Updated {role} release metadata to {VERSION}; mod scripts unchanged.'
        return 'Already installed; no changes.'
    if old and not update:raise ValueError('Existing release found; use --update after backing up')
    mods.mkdir(exist_ok=True)
    backup=None
    if old:
        backup=safe_path(game,'BS2-Coop-install-backups');backup.mkdir(exist_ok=True)
        backup=Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'),dir=backup));shutil.copy2(manifest,backup/manifest.name)
        for name in files:
            (backup/name).mkdir();shutil.copy2(planned[name][0],backup/name/'main.rb')
    touched=[]
    created_dirs=[]
    try:
        for name,(target,data) in planned.items():
            # A newly introduced module must not leave an unmanaged empty
            # directory if the write fails before its first atomic replace.
            if not target.parent.exists():
                target.parent.mkdir()
                created_dirs.append(target.parent)
            atomic(target,data);touched.append(name)
        if any(sha(target)!=hashes[name] for name,(target,_) in planned.items()):raise OSError('Read-back hash mismatch')
        atomic(manifest,(json.dumps(new_manifest,sort_keys=True,indent=2)+'\n').encode())
    except BaseException:
        try:
            for name in reversed(touched):
                target=planned[name][0]
                if backup and name in files:atomic(target,(backup/name/'main.rb').read_bytes())
                elif target.exists():target.unlink()
        finally:
            # Remove only empty directories created by this transaction.
            # Never recursively remove a preexisting or now nonempty folder.
            for directory in reversed(created_dirs):
                try:directory.rmdir()
                except OSError:pass
        raise
    return f'Installed {role} {VERSION}; {len(hashes)} modules.'

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('role',choices=['host','guest']);p.add_argument('--game',required=True,type=Path);p.add_argument('--update',action='store_true');p.add_argument('--confirmed-closed',action='store_true');a=p.parse_args()
    if not a.confirmed_closed:p.error('Close the game, then use --confirmed-closed')
    try:print(install(a.game,a.role,a.update))
    except (ValueError,OSError) as exc:p.error(str(exc))
if __name__=='__main__':main()
