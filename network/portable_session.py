"""Separate host/guest launchers for an explicitly trusted private network.

No firewall changes, discovery, external relay or public bind. Password is
entered locally, not put on the command line. Each player owns a game copy.
"""
import argparse,asyncio,getpass,hashlib,ipaddress,os,subprocess,re
from pathlib import Path
from bridge import run_bridge,write_atomic
from checkpoint_binding import clear_profile_checkpoint_environment
from checkpoint_repo import CheckpointRepository,CheckpointError,CheckpointPathError,checkpoint_local_path
from checkpoint_picker import verify_checkpoint_choice,manifest_fingerprint,CheckpointSelectionError
from story_event_rules import ALL_EVENT_RULES
from story_progress_rules import STORY_RULES
from process_guard import guard_game,guard_operation
from protocol import MAX_FRAME
from connection_errors import ConnectionFailure, bind_error_code
from server import Session
from archive_profile import LEGACY_17,FULL_1_4,classify_archive_hashes,require_launch_profile,profile_session_build_id
BUILD_TAG=b'BS2-coop-v0.55-alpha'
REVERSE_BUILD_TAG=b':reverse-alpha-checkpoint-v1'
# Explicit private experiment only; ordinary launch stays unchanged.
REVERSE_ENV=('JOIN','ACTION','PARITY','ESCAPE','DEATH','PARTIAL','OWNER_ESCAPE',
             'RAISE','SKILL14','ITEM1','OWNER_TERMINAL','RAISE34','SKILL15','SKILL25','SKILL28','SKILL30','SKILL9')
def reverse_bridge_options(enabled):
    return dict(reverse_enabled=enabled,reverse_parity_enabled=enabled,
                reverse_partial_death_enabled=enabled,reverse_owner_escape_enabled=enabled,
                reverse_item1_enabled=enabled,reverse_owner_terminal_enabled=enabled)
EXPECTED_ORIGINAL=LEGACY_17.pristine_sha256
EXPECTED_PATCHED=LEGACY_17.patched_sha256
PRIVATE_NETS=tuple(ipaddress.ip_network(v) for v in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','100.64.0.0/10','fc00::/7'))
def trusted_address(value):
    addr=ipaddress.ip_address(value)
    if addr.is_loopback or any(addr.version==v.version and addr in v for v in PRIVATE_NETS):return addr
    raise ValueError('only loopback or explicit private/VPN network addresses are permitted')
def digest_file(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        while chunk:=f.read(262144):h.update(chunk)
    return h.hexdigest()
def session_build_id(reverse_alpha=False, patched_digest=None):
    """Existing wire compatibility digest; use only after archive verification."""
    if patched_digest is None:patched_digest=EXPECTED_PATCHED
    if (type(reverse_alpha) is not bool or type(patched_digest) is not str or len(patched_digest)!=64 or
            any(c not in '0123456789abcdef' for c in patched_digest)):
        raise ValueError('invalid build fingerprint input')
    if patched_digest==FULL_1_4.patched_sha256:require_launch_profile(FULL_1_4)
    if patched_digest==LEGACY_17.patched_sha256:return profile_session_build_id(LEGACY_17,BUILD_TAG,reverse_alpha,REVERSE_BUILD_TAG)
    return hashlib.sha256(BUILD_TAG+(REVERSE_BUILD_TAG if reverse_alpha else b'')+b':'+patched_digest.encode('ascii')).hexdigest()

def game_fingerprint(folder,reverse_alpha=False):
    folder=Path(folder)
    patched=folder/'Game.rgss3a'
    if not patched.is_file():
        raise ValueError('unsupported patched game archive; use the tested build and loader order')
    patched_digest=digest_file(patched)
    backup=folder/'Game.rgss3a.original.bak'
    if patched_digest==FULL_1_4.patched_sha256:
        require_launch_profile(classify_archive_hashes(patched_digest,digest_file(backup) if backup.exists() else None))
    if patched_digest!=EXPECTED_PATCHED:
        raise ValueError('unsupported patched game archive; use the tested build and loader order')
    if backup.exists() and digest_file(backup)!=EXPECTED_ORIGINAL:
        raise ValueError('original archive backup does not match supported build')
    return session_build_id(reverse_alpha)
def required_role_modules(role,reverse_alpha=False):
    """Exact existing launch requirements, shared with read-only diagnostics."""
    if role not in ('host','guest'):raise ValueError('invalid role')
    required=['bs2_coop_probe','bs2_coop_event_interaction','bs2_coop_shared_event','bs2_coop_avatar','bs2_coop_map','bs2_coop_guest_inventory','bs2_coop_dialogue','bs2_coop_guest_character','bs2_coop_solo']
    required+=['bs2_coop_host_attack','bs2_coop_guest_slot','bs2_coop_checkpoint'] if role=='host' else ['bs2_coop_native_preview','bs2_coop_follow_host']
    if reverse_alpha:
        required+=['bs2_coop_reverse_host_join','bs2_coop_reverse_wire','bs2_coop_reverse_preview'] if role=='host' else ['bs2_coop_reverse_owner','bs2_coop_reverse_departed_map']
    return tuple(required)
def prepare(folder,work,role,reverse_alpha=False):
    # Imported lazily: diagnostics imports this module's launch constants.
    # Validate exactly the role and native module bytes this release ships.
    # Fail before clearing any IPC or creating the isolated work profile.
    from connection_diagnostics import require_current_install
    folder=require_current_install(folder,role);work=Path(work).resolve()
    if not (folder/'Game.exe').is_file():raise ValueError('Game.exe missing')
    for name in required_role_modules(role,reverse_alpha):
        if not (folder/'Mods'/name/'main.rb').is_file():raise ValueError('required '+role+' mod missing: '+name)
    fingerprint=game_fingerprint(folder,reverse_alpha)
    ipc=folder/'Mods'/'bs2_coop_probe'
    # Clear only our own transient files, not saves or game assets.
    for name in ('position.tsv','avatar.tsv','hud-local.tsv','hud-peer.tsv','event-report.tsv','event-command.tsv','guest-bag-offer.tsv','guest-bag-update.tsv','dialogue-out.tsv','dialogue-cursor.tsv','guest-character-offer.tsv','guest-character-update.tsv','guest-equip-command.tsv','solo-command.tsv','signal-command.tsv','signals.tsv'):
        write_atomic(ipc/name,'')
    # Clear all known transient reverse rows even on normal launch; private
    # flags never inherit a previous session, and no stale offer may replay.
    for name in ('reverse-command.tsv','reverse-receipt.tsv','reverse-status.tsv',
                 'reverse-observation.tsv','reverse-stats.tsv','reverse-input.tsv',
                 'reverse-bag-state.tsv','reverse-character-state.tsv','reverse-settlement.tsv',
                 'reverse-result-host.tsv','reverse-result-guest.tsv','reverse-parity.tsv',
                 'reverse-escape-result.tsv','reverse-partial.tsv','reverse-partial-reward.tsv',
                 'reverse-owner.tsv','reverse-owner-terminal.tsv','reverse-current-bag.tsv',
                 'reverse-item-status.tsv','checkpoint-writer.tsv','checkpoint-result.tsv','checkpoint-idle.tsv','checkpoint-autosave.tsv','checkpoint-monitor.tsv','checkpoint-solo-ready.tsv'):
        write_atomic(ipc/name,'')
    profile=work/'profile';temp=work/'temp'
    appdata=profile/'AppData'/'Roaming';local=profile/'AppData'/'Local'
    for p in (temp,profile,appdata,local):p.mkdir(parents=True,exist_ok=True)
    env=os.environ.copy()
    # Stock launch remains legacy-only: inherited profile markers are untrusted.
    clear_profile_checkpoint_environment(env)
    env['BS2_COOP_BUILD_PROFILE']=LEGACY_17.profile_id
    # These are role/selection specific, never implicit from a previous launch.
    for key in ("BS2_COOP_RESUME_GENERATION","BS2_COOP_RESUME_ENGINE_SHA256","BS2_COOP_RESUME_ENGINE_SIZE","BS2_COOP_CHECKPOINT_DIR","BS2_COOP_AUTO_JOIN","BS2_COOP_IDLE_REPORTING","BS2_COOP_AUTOSAVE"):
        env.pop(key,None)
    for key in list(env):
        if key.startswith('BS2_REVERSE_') and key.endswith('_PRIVATE'):env.pop(key,None)
    for feature in REVERSE_ENV:
        key='BS2_REVERSE_'+feature+'_PRIVATE'
        env.pop(key,None)
        if reverse_alpha:env[key]='1'
    env.update(TEMP=str(temp),TMP=str(temp),USERPROFILE=str(profile),APPDATA=str(appdata),LOCALAPPDATA=str(local))
    return folder,work,ipc,env,fingerprint
async def host(args,password):
    with guard_operation(args.game):
        return await _host(args,password)

async def _host(args,password):
    addr=trusted_address(args.address)
    reverse_alpha=getattr(args,'reverse_alpha',False)
    autosave=getattr(args,'autosave',False)
    if type(autosave) is not bool:raise ValueError('autosave must be boolean')
    selected=None
    try:work_path=checkpoint_local_path(args.work)
    except CheckpointPathError as exc:raise CheckpointSelectionError('unsafe') from exc
    if args.resume_checkpoint:
        game_path=Path(args.game).resolve()
        if work_path==game_path or game_path in work_path.parents:raise ValueError('Use a separate work folder / Выбери отдельную папку коопа')
        # Do not clear IPC or create profiles before verifying a selected save.
        selected=verify_checkpoint_choice(work_path,args.resume_checkpoint,getattr(args,'checkpoint_fingerprint',None))
    folder,work,ipc,env,build=prepare(args.game,work_path,'host',reverse_alpha)
    repo=CheckpointRepository(work/'checkpoints',STORY_RULES)
    s=Session(password,progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES,build_id=build,
              reverse_parity=reverse_alpha,reverse_partial_death=reverse_alpha,
              reverse_owner_escape=reverse_alpha,reverse_strict_skill=reverse_alpha,
              reverse_item1=reverse_alpha,reverse_owner_terminal=reverse_alpha,reverse_enabled=reverse_alpha,autosave_enabled=autosave,solo_checkpoint_enabled=not autosave)
    env['BS2_COOP_CHECKPOINT_DIR']=str(repo.root)
    if autosave:
        env['BS2_COOP_IDLE_REPORTING']='1'
        env['BS2_COOP_AUTOSAVE']='1'
    if selected:
        # Re-read complete committed data before starting any listener or game.
        try:checkpoint=repo.seed(s.progress,selected.generation)
        except (CheckpointError,OSError) as exc:raise CheckpointSelectionError('changed') from exc
        if manifest_fingerprint(checkpoint)!=selected.fingerprint:raise CheckpointSelectionError('changed')
        if checkpoint.get('guest_bag') is not None:s.guest_bag.seed(checkpoint['guest_bag'])
        if checkpoint.get('guest_character') is not None:s.guest_character.seed(checkpoint['guest_character'])
        env['BS2_COOP_RESUME_GENERATION']=selected.generation
        # Native RGSS hashes the exact bounded bytes before Marshal.load.
        env['BS2_COOP_RESUME_ENGINE_SHA256']=checkpoint['engine_sha256']
        env['BS2_COOP_RESUME_ENGINE_SIZE']=str(checkpoint['engine_size'])
    try:
        listener=await asyncio.start_server(s.handle,'127.0.0.1',args.port,limit=MAX_FRAME)
    except OSError as exc:
        await s.close()
        raise ConnectionFailure(bind_error_code(exc)) from None
    port=listener.sockets[0].getsockname()[1]
    lan=None;task=None
    try:
        # Reserve host slot locally before exposing the private-network listener.
        ready=asyncio.Event()
        task=asyncio.create_task(run_bridge('127.0.0.1',port,args.name,ipc,password=password,ready=ready,progress_enabled=True,event_enabled=True,checkpoint_repo=repo,build_id=build,resume_token_file=work/'host-token.txt',bag_enabled=True,dialogue_enabled=True,character_enabled=True,solo_enabled=True,checkpoint_commit=s.commit_local_checkpoint,checkpoint_idle_reporting=autosave,autosave_enabled=autosave,expected_slot=1,solo_checkpoint_enabled=not autosave,**reverse_bridge_options(reverse_alpha)))
        await asyncio.wait_for(ready.wait(),5)
        if str(addr)!='127.0.0.1':
            try:
                lan=await asyncio.start_server(s.handle,str(addr),port,limit=MAX_FRAME)
            except OSError as exc:
                raise ConnectionFailure(bind_error_code(exc)) from None
        print(f'Host ready: {addr}:{port}. Use only trusted LAN/VPN; do not port-forward.',flush=True)
        proc=subprocess.Popen([str(folder/'Game.exe')],cwd=folder,env=env)
        await guard_game(proc,task)
    finally:
        if task and not task.done():task.cancel();await asyncio.gather(task,return_exceptions=True)
        if lan:lan.close();await lan.wait_closed()
        listener.close();await listener.wait_closed();await s.close()
def read_guest_resume_token(work):
    # Fail before touching IPC/profile on a missing or malformed local token.
    # The server still authenticates a syntactically valid token and role.
    try:
        path=checkpoint_local_path(Path(work)/'guest-token.txt')
        if not path.is_file():raise ValueError('missing token')
        with path.open('rb') as f:raw=f.read(131)
        token=raw.decode('ascii').strip()
        if len(raw)>130 or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}',token):
            raise ValueError('invalid token')
    except (OSError,ValueError) as exc:
        raise ConnectionFailure('game-resume-invalid') from None
    return token

async def guest(args,password):
    with guard_operation(args.game):
        return await _guest(args,password)

async def _guest(args,password):
    if getattr(args,'autosave',False):raise ValueError('only host enables autosave')
    if getattr(args,'resume_checkpoint',None):raise ValueError('Only host can resume a checkpoint / Только хост загружает сохранение')
    addr=trusted_address(args.address)
    reverse_alpha=getattr(args,'reverse_alpha',False)
    resume=read_guest_resume_token(args.work) if args.reconnect else None
    folder,work,ipc,env,build=prepare(args.game,args.work,'guest',reverse_alpha)
    env['BS2_COOP_AUTO_JOIN']='1'
    env['BS2_COOP_IDLE_REPORTING']='1'
    token_file=work/'guest-token.txt'
    ready=asyncio.Event()
    task=asyncio.create_task(run_bridge(str(addr),args.port,args.name,ipc,password=password,resume=resume,ready=ready,progress_enabled=True,event_enabled=True,build_id=build,resume_token_file=token_file,bag_enabled=True,dialogue_enabled=True,character_enabled=True,solo_enabled=True,checkpoint_idle_reporting=True,expected_slot=2,**reverse_bridge_options(reverse_alpha)))
    try:
        # If connection fails immediately, don't start an offline game window.
        waiter=asyncio.create_task(ready.wait())
        done,_=await asyncio.wait((task,waiter),timeout=7,return_when=asyncio.FIRST_COMPLETED)
        if task in done:task.result()
        if not ready.is_set():raise ValueError('connection did not become ready')
        proc=subprocess.Popen([str(folder/'Game.exe')],cwd=folder,env=env)
        await guard_game(proc,task)
    finally:
        if 'waiter' in locals() and not waiter.done():waiter.cancel();await asyncio.gather(waiter,return_exceptions=True)
        if not task.done():task.cancel();await asyncio.gather(task,return_exceptions=True)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('role',choices=('host','guest'))
    p.add_argument('--game',required=True,type=Path)
    p.add_argument('--work',required=True,type=Path)
    p.add_argument('--address',default='127.0.0.1')
    p.add_argument('--port',type=int,default=38765)
    p.add_argument('--name',default='Player')
    p.add_argument('--trusted-private-network',action='store_true',help='Confirm an existing trusted private LAN/VPN; never exposes public IP')
    p.add_argument('--reverse-alpha',action='store_true',help='Private experimental reverse native join; both players must opt in')
    p.add_argument('--autosave',action='store_true',help='Opt in to conservative host-only co-op checkpoint autosave')
    p.add_argument('--resume-checkpoint')
    p.add_argument('--reconnect',action='store_true')
    a=p.parse_args()
    addr=trusted_address(a.address)
    if not 1<=a.port<=65535:p.error('port must be 1..65535')
    if not addr.is_loopback and not a.trusted_private_network:p.error('explicit trusted private network confirmation required')
    if a.role=='guest' and a.resume_checkpoint:p.error('only host resumes a checkpoint')
    if a.role=='guest' and a.autosave:p.error('only host enables autosave')
    if a.role=='host' and a.reconnect:p.error('host starts a new session')
    password=getpass.getpass('Session password (same on both computers): ')
    if not addr.is_loopback and len(password)<12:p.error('private network password must be at least 12 characters')
    asyncio.run((host if a.role=='host' else guest)(a,password))
if __name__=='__main__':main()
