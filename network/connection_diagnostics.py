"""Read-only local checks and a single, opt-in private TCP test.

A TCP test deliberately does not send a hello frame: a real Client.connect()
would reserve a gameplay slot. No result retains addresses, paths or secrets.
"""
import argparse
import asyncio
import hashlib
import os
import ipaddress
import json
import socket
import stat
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from connection_errors import ConnectionFailure, tcp_error_code
from archive_profile import LEGACY_17,FULL_1_4,classify_archive_hashes,bind_install_manifest
from portable_session import (BUILD_TAG, EXPECTED_PATCHED, EXPECTED_ORIGINAL, required_role_modules,
                              trusted_address, session_build_id)

MAX_ARCHIVE = 512 * 1024 * 1024
MAX_MANIFEST = 64 * 1024
MAX_MODULE = 2 * 1024 * 1024
PACKAGE_ROOT = Path(__file__).resolve().parents[1]
VERSION_LABEL = BUILD_TAG.decode('ascii').removeprefix('BS2-coop-v')

# Deliberate public-code allowlists, not recursive arbitrary file hashing.
# When a release adds/removes an executable module, update this reviewed list.
# Unrecognized Python/co-op source names make the comparison unavailable.
PUBLIC_ROOT_FILES=('Start-Coop.cmd','install_mods.py','launcher.py','scripts/Repair-LoaderOrder.ps1')
PUBLIC_NETWORK_FILES=(
    'archive_profile.py', 'avatar_profile.py', 'background_diagnostics.py', 'battle_command_ipc.py', 'battle_input_queue.py', 'battle_observation.py',
    'battle_stats.py', 'bridge.py', 'checkpoint_binding.py', 'checkpoint_idle.py', 'checkpoint_launch_gate.py', 'checkpoint_picker.py',
    'checkpoint_repo.py', 'client.py', 'connection_diagnostics.py', 'connection_errors.py',
    'dialogue.py', 'dialogue_ipc.py', 'event_intents.py', 'event_ipc.py', 'event_rule_review.py',
    'expanded_progress_rules.py', 'gameplay.py', 'guest_bag.py', 'guest_bag_ipc.py',
    'guest_character.py', 'guest_character_ipc.py', 'map_signal_ipc.py', 'map_signals.py',
    'partner_hud.py', 'pickup_rules.py', 'portable_session.py', 'process_guard.py',
    'progress_ipc.py', 'protocol.py', 'quest_rules.py', 'reverse_battle.py', 'reverse_ipc.py',
    'server.py', 'solo_battle.py', 'solo_ipc.py', 'story_event_rules.py',
    'story_progress_rules.py', 'world_progress_store.py', 'world_state_ipc.py',
)
PUBLIC_ROLE_MODULES={
    'host':(
        'bs2_coop_avatar', 'bs2_coop_background_monitor', 'bs2_coop_checkpoint', 'bs2_coop_dialogue',
        'bs2_coop_event_interaction', 'bs2_coop_guest_character', 'bs2_coop_guest_inventory',
        'bs2_coop_guest_slot', 'bs2_coop_host_attack', 'bs2_coop_map', 'bs2_coop_map_signals',
        'bs2_coop_partner_hud', 'bs2_coop_probe', 'bs2_coop_reverse_host_join',
        'bs2_coop_reverse_preview', 'bs2_coop_reverse_wire', 'bs2_coop_rewards',
        'bs2_coop_shared_event', 'bs2_coop_solo',
    ),
    'guest':(
        'bs2_coop_avatar', 'bs2_coop_background_monitor', 'bs2_coop_battle_input_view', 'bs2_coop_battle_stats_view',
        'bs2_coop_dialogue', 'bs2_coop_event_interaction', 'bs2_coop_follow_host',
        'bs2_coop_guest_character', 'bs2_coop_guest_inventory', 'bs2_coop_map',
        'bs2_coop_map_signals', 'bs2_coop_native_preview', 'bs2_coop_partner_hud',
        'bs2_coop_probe', 'bs2_coop_reverse_departed_map', 'bs2_coop_reverse_owner',
        'bs2_coop_shared_event', 'bs2_coop_solo',
    ),
}
PARITY_CODE_LENGTH=16

MESSAGES = {
    'bad-selection': ('Выбери корректную роль и режим.', 'Choose a valid role and mode.'),
    'bad-game-folder': ('Выбери локальную папку тестовой игры.', 'Choose a local test game folder.'),
    'missing-game-exe': ('Не найден Game.exe. Проверь папку игры.', 'Game.exe not found. Check the game folder.'),
    'missing-role-mod': ('Не найден нужный мод для выбранной роли/режима. Проверь установку.', 'A required role/mode module is missing. Check installation.'),
    'local-check-unavailable': ('Не удалось проверить локальные файлы; результат неизвестен.', 'Could not verify local files; result unknown.'),
    'unsupported-archive': ('Архив игры или резервная копия не совпадают с проверенной сборкой. Не обходи проверку.', 'Game archive/backup does not match the supported build. Do not bypass the check.'),
    'full-candidate-unqualified': ('Полная версия 1.4 распознана, но ещё не подтверждена для запуска мода.', 'Full 1.4 candidate identified, but not launch qualified.'),
    'local-compatible': ('Архив игры совпадает с проверенной сборкой, необходимые файлы присутствуют.', 'Game archive matches the supported build; required files are present.'),
    'manifest-unavailable': ('Сведения установщика не проверены; наличие файлов не доказывает версию.', 'Installer metadata not verified; file presence does not prove the version.'),
    'manifest-role-mismatch': ('Сведения установщика относятся к другой роли. Проверь копию игры.', 'Installer metadata indicates a different role. Check the game copy.'),
    'manifest-version-mismatch': ('Сведения установщика относятся к другой версии. Проверь обновление мода.', 'Installer metadata indicates a different release. Check the mod update.'),
    'manifest-content-mismatch': ('Установленные скрипты не совпадают с файлами этой версии. Проверь установку и резервную копию.', 'Installed scripts differ from this release. Check installation and your backup.'),
    'manifest-matches': ('Файлы модов совпадают с пакетом и сведениями установщика этой версии.', 'Mod files match this release package and installer metadata.'),
    'tcp-not-requested': ('Сетевая проверка не запрошена.', 'Network test not requested.'),
    'host-local-only': ('Хост: только локальная проверка. Запусти хоста, затем проверь соединение на ПК гостя.', 'Host: local checks only. Start the host, then check on the guest PC.'),
    'bad-address': ('Введи частный IP хоста (VPN/локальная сеть), не домен или публичный IP.', 'Enter the host private/VPN IP, not a hostname or public IP.'),
    'bad-port': ('Номер порта должен быть от 1 до 65535.', 'Port must be from 1 to 65535.'),
    'trust-required': ('Подтверди доверенную сеть. Проверка не выполнена.', 'Confirm a trusted network. Test not run.'),
    'tcp-accepted': ('TCP-порт ответил (одно соединение). Это ещё не вход в игру.', 'The TCP port accepted a connection. Game login is not verified.'),
    'tcp-refused': ('Соединение отклонено. Проверь, запущен ли хост на этом порту и в той же сети.', 'Connection refused. Check the host/listener and private network.'),
    'tcp-timeout': ('Ответа за время проверки не получено; проверь адрес, VPN и доступность хоста. Причина точно не установлена.', 'Timed out. Check address, VPN and host availability; cause unknown.'),
    'tcp-unreachable': ('ОС сообщает, что сеть или хост недоступны. Проверь VPN/локальную сеть.', 'OS reports network or host unreachable. Check the private network/VPN.'),
    'tcp-other-error': ('Проверка соединения не завершилась; причина неизвестна.', 'Connection check failed; cause unknown.'),
    'game-protocol-mismatch': ('При входе хост сообщил о несовпадении протокола. Обнови оба мода до одной версии.', 'At login the endpoint reported a protocol mismatch. Use the same release.'),
    'game-build-mismatch': ('При входе сообщено о несовпадении сборки/режима. Проверь версии, поддерживаемую игру и экспериментальный режим у обоих.', 'At login the endpoint reported a build/mode mismatch. Check release, supported game and both mode settings.'),
    'game-role-mismatch': ('Неподходящая роль сессии. Проверьте копию игры и токен повторного подключения.', 'Session role does not match your selected game role. Check the game copy and reconnect token.'),
    'game-password-rejected': ('При входе сообщено о неверном пароле сессии. Проверь пароль локально.', 'The endpoint reported an incorrect session password. Recheck it locally.'),
    'game-resume-invalid': ('Не удалось переподключиться: токен не подходит. Проверь свою сессию, не заменяй токен автоматически.', 'Reconnect refused: token invalid. Check the session; do not overwrite the token automatically.'),
    'game-resume-unknown-or-connected': ('Не удалось переподключиться: токен не подходит или игрок уже подключён. Проверь открытую игру и сессию.', 'Reconnect refused: token unknown or player already connected. Check the open game and session.'),
    'game-full': ('Сессия занята, отключённые игроки могут сохранять слоты.', 'Session is full; disconnected players may reserve slots.'),
    'game-name-invalid': ('Проверь имя игрока (1–24 печатных символа).', 'Check the player name (1–24 printable characters).'),
    'game-handshake-timeout': ('Вход в игру не завершён: время ожидания истекло.', 'Game login did not complete before timeout.'),
    'game-disconnected': ('Связь прервалась во время входа в игру.', 'Connection closed during game login.'),
    'game-closed-required': ('Игра ещё открыта или выполняется другая операция. Закрой игру и повтори.', 'The selected game is still running or another operation is active. Close the game and retry.'),
    'game-process-check-failed': ('Не удалось проверить, закрыта ли игра. Операция не выполнена.', 'Could not verify whether the selected game is closed. No operation performed.'),
    'game-bridge-stopped': ('Сетевой мост остановился, но игра ещё открыта. Закрой её вручную перед новым запуском.', 'The network bridge stopped, but the game is still open. Close it manually before restarting.'),
    'game-response-invalid': ('Не удалось завершить подключение к игре. Проверь, что хост запущен с тем же модом.', 'Game login could not be completed. Check the host is running the same mod.'),
    'host-bind-address-unavailable': ('Не удалось открыть выбранный локальный адрес хоста. Проверь, что IP назначен этому ПК/VPN.', 'Host could not bind the selected local address. Verify its IP/VPN assignment.'),
    'host-bind-port-in-use': ('Порт уже используется. Проверь, не запущена ли другая сессия; не останавливай чужие процессы.', 'Port is in use. Check for an existing session; do not stop unrelated processes.'),
    'host-bind-other-error': ('Не удалось открыть порт хоста; причина неизвестна.', 'Host could not open the listener; cause unknown.'),
    'start-other-error': ('Не удалось запустить игру; диагностика не установила причину. Проверь папку игры и установку.', 'Game start failed; diagnostics did not identify the cause. Check the game folder and installation.'),
}

def message(code):
    return ' / '.join(MESSAGES.get(code, MESSAGES['start-other-error']))

@dataclass(frozen=True)
class LocalResult:
    code: str
    manifest: str = 'manifest-unavailable'

@dataclass(frozen=True)
class TcpResult:
    code: str
    loopback: bool = False
    elapsed_ms: int | None = None

@dataclass(frozen=True)
class ParityCodes:
    session: str
    package: str

@dataclass(frozen=True)
class Report:
    role: str
    reverse_alpha: bool
    local: LocalResult
    tcp: TcpResult
    parity: ParityCodes | None = None

def _valid_short_code(value):
    return type(value) is str and len(value)==PARITY_CODE_LENGTH and all(c in '0123456789abcdef' for c in value)

def render_report(report):
    """Fixed strings only. Safe to share; no addresses, ports or paths."""
    role = {'host': 'Хост / Host', 'guest': 'Гость / Guest'}.get(report.role, '?')
    mode = ('Экспериментальный / Experimental' if report.reverse_alpha is True
            else 'Обычный / Normal')
    lines = [f'BS2 Co-op {VERSION_LABEL}', f'{role} · {mode}',
             message(report.local.code), message(report.local.manifest)]
    parity=report.parity
    if (report.local.code=='local-compatible' and report.local.manifest=='manifest-matches' and
            isinstance(parity,ParityCodes) and _valid_short_code(parity.session) and _valid_short_code(parity.package)):
        lines.extend([f'Код сессии / Session code: {parity.session}',
                      f'Код пакета / Package code: {parity.package}',
                      'На обоих ПК сверьте версию, режим и оба кода. Роли должны отличаться. / Compare version, mode and both codes on the two PCs; roles must differ.',
                      'Совпадение кодов не доказывает работу сети. / Matching short codes do not prove connectivity or authenticity.'])
    else:
        lines.append('Коды сверки недоступны: нужна успешная проверка файлов и пакета. / Comparison codes unavailable: verify local files and package.')
    lines.append(message(report.tcp.code))
    if report.tcp.loopback:
        lines.append('Только проверка на этом ПК / Same-PC test only')
    if report.tcp.code == 'tcp-accepted' and type(report.tcp.elapsed_ms) is int:
        ms = max(0, min(report.tcp.elapsed_ms, 3000))
        lines.append(f'Установка TCP, одна проба / TCP connect, one sample: {ms} ms')
        lines.append('Не игровой пинг / Not in-game ping')
    return '\n'.join(lines)

def render_start_failure(exc):
    if isinstance(exc, ConnectionFailure):
        result=message(exc.code)
        if exc.code.startswith('manifest-'):
            result+='\nЗакрой игру, выбери «Установить / обновить». Если старая неуправляемая установка мешает, используй отдельную чистую копию игры. / Close the game and use Install/update. If an old unmanaged installation blocks updating, use a separate clean game copy.'
        return result
    # No raw exceptions in this path: even OSError can embed identifiers.
    return message('start-other-error')

class LocalUnsafe(ValueError):
    pass

def _safe_stat(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or (
            getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise LocalUnsafe('reparse path')
    return info

def _local_drive(anchor):
    if sys.platform != 'win32':
        return True
    # UNC is rejected before this call. Avoid reading even a selected drive
    # if Windows reports it as remote, missing or unknown.
    import ctypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    get_drive_type = kernel.GetDriveTypeW
    get_drive_type.argtypes = (ctypes.c_wchar_p,)
    get_drive_type.restype = ctypes.c_uint
    return get_drive_type(anchor) in (2,3,5,6)

def _local_folder(value):
    if not str(value).strip():
        raise LocalUnsafe('empty path')
    folder = Path(value).expanduser().absolute()
    if ('..' in folder.parts or str(folder).startswith(('\\\\', '//'))):
        raise LocalUnsafe('not a local literal path')
    if not _local_drive(folder.anchor):
        raise LocalUnsafe('remote or unavailable drive')
    # Only the selected root's ancestors, never enumerate other directories.
    for path in reversed((folder, *folder.parents)):
        if not stat.S_ISDIR(_safe_stat(path).st_mode):
            raise LocalUnsafe('not a directory')
    return folder

def _checked_file(folder, relative, max_size=None):
    parts = Path(relative).parts
    path = folder
    for part in parts[:-1]:
        path = path / part
        if not stat.S_ISDIR(_safe_stat(path).st_mode):
            raise LocalUnsafe('not a directory')
    path = path / parts[-1]
    info = _safe_stat(path)
    if not stat.S_ISREG(info.st_mode) or (max_size is not None and info.st_size > max_size):
        raise LocalUnsafe('not a bounded regular file')
    return path

def _bounded_read(path, limit):
    with path.open('rb') as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise LocalUnsafe('file grew beyond limit')
    return data

def _archive_hash(path, limit):
    """Bounded actual bytes plus regular-file metadata checks before/after."""
    def metadata(info):
        if (not stat.S_ISREG(info.st_mode) or info.st_size > limit
                or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise LocalUnsafe('unsafe archive metadata')
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns
    expected = metadata(_safe_stat(path))
    h = hashlib.sha256()
    remaining = limit
    size = 0
    with path.open('rb') as f:
        if metadata(os.fstat(f.fileno())) != expected:
            raise LocalUnsafe('archive changed before read')
        while True:
            chunk = f.read(min(262144, remaining + 1))
            if not chunk:
                break
            if len(chunk) > remaining:
                raise LocalUnsafe('archive grew beyond limit')
            h.update(chunk)
            remaining -= len(chunk)
            size += len(chunk)
        if size != expected[2] or metadata(os.fstat(f.fileno())) != expected:
            raise LocalUnsafe('archive changed during read')
    if metadata(_safe_stat(path)) != expected:
        raise LocalUnsafe('archive changed during check')
    return h.hexdigest()


def _module_hash(path):
    return hashlib.sha256(_bounded_read(path, MAX_MODULE)).hexdigest()

def _manifest_status(folder, role):
    try:
        path = _checked_file(folder, 'Mods/.bs2-coop-install.json', MAX_MANIFEST)
        value = json.loads(_bounded_read(path, MAX_MANIFEST).decode('utf-8'))
        if type(value) is not dict or set(value) not in ({'role','version','files'},{'role','version','files','archive_profile'}):
            return 'manifest-unavailable'
        if type(value['role']) is not str or value['role'] not in ('host','guest'):
            return 'manifest-unavailable'
        if value['role'] != role:
            return 'manifest-role-mismatch'
        try:
            bind_install_manifest(value,LEGACY_17,role)
        except ValueError:
            return 'manifest-content-mismatch'
        if type(value['version']) is not str:
            return 'manifest-unavailable'
        if value['version'] != VERSION_LABEL:
            return 'manifest-version-mismatch'
        # Trust names from the shipped package only, never manifest paths.
        for directory in (PACKAGE_ROOT / role, PACKAGE_ROOT / role / 'Mods'):
            if not stat.S_ISDIR(_safe_stat(directory).st_mode):
                return 'manifest-unavailable'
        source = PACKAGE_ROOT / role / 'Mods'
        names = {path.parent.name for path in source.glob('bs2_coop_*/main.rb')}
        if not names or type(value['files']) is not dict or set(value['files']) != set(names):
            return 'manifest-unavailable'
        # An extra co-op module may shadow hooks from the exact release.
        # Only names within this selected Mods directory are inspected; do
        # not read contents outside the shipped co-op allowlist.
        installed_names={path.name for path in (folder/'Mods').glob('bs2_coop_*')}
        if installed_names!=names:
            return 'manifest-content-mismatch'
        for name in sorted(names):
            supplied = value['files'][name]
            if type(supplied) is not str or len(supplied) != 64 or any(
                    ch not in '0123456789abcdef' for ch in supplied):
                return 'manifest-unavailable'
            actual = _checked_file(folder, f'Mods/{name}/main.rb', MAX_MODULE)
            src = _checked_file(PACKAGE_ROOT, f'{role}/Mods/{name}/main.rb', MAX_MODULE)
            expected_hash = _module_hash(src)
            if supplied != expected_hash or _module_hash(actual) != expected_hash:
                return 'manifest-content-mismatch'
        return 'manifest-matches'
    except (OSError, ValueError, UnicodeError, RecursionError):
        return 'manifest-unavailable'

def require_current_install(game, role):
    """Fail closed before launch writes IPC or opens a listener."""
    if role not in ('host','guest'):
        raise ValueError('invalid role')
    try:
        folder=_local_folder(game)
    except (OSError,ValueError,TypeError):
        raise ConnectionFailure('manifest-unavailable') from None
    status=_manifest_status(folder,role)
    if status!='manifest-matches':
        raise ConnectionFailure(status)
    return folder


def local_preflight(game, role, reverse_alpha=False):
    """Reads only approved game folder metadata/files, no prepare()/save access."""
    if role not in ('host','guest') or type(reverse_alpha) is not bool:
        return LocalResult('bad-selection')
    try:
        folder = _local_folder(game)
    except FileNotFoundError:
        return LocalResult('bad-game-folder')
    except (OSError, ValueError, TypeError):
        return LocalResult('local-check-unavailable')
    try:
        _checked_file(folder, 'Game.exe')
    except FileNotFoundError:
        return LocalResult('missing-game-exe')
    except (OSError, ValueError):
        return LocalResult('local-check-unavailable')
    try:
        for name in required_role_modules(role, reverse_alpha):
            _checked_file(folder, f'Mods/{name}/main.rb', MAX_MODULE)
    except FileNotFoundError:
        return LocalResult('missing-role-mod')
    except (OSError, ValueError):
        return LocalResult('local-check-unavailable')
    try:
        patched = _checked_file(folder, 'Game.rgss3a', MAX_ARCHIVE)
    except FileNotFoundError:
        return LocalResult('unsupported-archive')
    except (OSError, ValueError):
        return LocalResult('local-check-unavailable')
    try:
        backup = _checked_file(folder, 'Game.rgss3a.original.bak', MAX_ARCHIVE)
    except FileNotFoundError:
        backup = None  # Existing launch checks backup only when present.
    except (OSError, ValueError):
        return LocalResult('local-check-unavailable')
    try:
        patched_digest=_archive_hash(patched, MAX_ARCHIVE)
        if patched_digest==FULL_1_4.patched_sha256:
            try:
                classify_archive_hashes(patched_digest,_archive_hash(backup, MAX_ARCHIVE) if backup is not None else None)
            except ValueError:
                return LocalResult('unsupported-archive')
            return LocalResult('full-candidate-unqualified')
        if patched_digest != EXPECTED_PATCHED:
            return LocalResult('unsupported-archive')
        if backup is not None and _archive_hash(backup, MAX_ARCHIVE) != EXPECTED_ORIGINAL:
            return LocalResult('unsupported-archive')
    except (OSError, ValueError):
        return LocalResult('local-check-unavailable')
    return LocalResult('local-compatible', _manifest_status(folder, role))

def public_parity_codes(reverse_alpha):
    """Short public code comparison, independent of role, paths or private data.

    Call only after verified local archive and role manifest. Hash the exact
    allowlisted shipped executable source bytes of both roles; unknown source
    layout fails closed, no unrelated user files are read.
    """
    try:
        root=_local_folder(PACKAGE_ROOT)
        network=root/'network'
        if not stat.S_ISDIR(_safe_stat(network).st_mode):raise LocalUnsafe('unsafe source network')
        if {p.name for p in network.glob('*.py')}!=set(PUBLIC_NETWORK_FILES):
            raise LocalUnsafe('unknown source layout')
        rels=list(PUBLIC_ROOT_FILES)+['network/'+n for n in PUBLIC_NETWORK_FILES]
        for role,names in PUBLIC_ROLE_MODULES.items():
            for directory in (root/role,root/role/'Mods'):
                if not stat.S_ISDIR(_safe_stat(directory).st_mode):raise LocalUnsafe('unsafe source role')
            src=root/role/'Mods'
            if {p.name for p in src.iterdir() if p.name.startswith('bs2_coop_')}!=set(names):
                raise LocalUnsafe('unknown source role layout')
            rels.extend(role+'/Mods/'+name+'/main.rb' for name in names)
        code=hashlib.sha256(b'BS2-COOP-PUBLIC-PARITY1\0'+BUILD_TAG+b'\0')
        for rel in sorted(rels):
            checksum=_archive_hash(_checked_file(root,rel,MAX_MODULE),MAX_MODULE)
            code.update(rel.encode('ascii')+b'\0'+checksum.encode('ascii')+b'\0')
        wire=session_build_id(reverse_alpha,EXPECTED_PATCHED)
        return ParityCodes(wire[:PARITY_CODE_LENGTH],code.hexdigest()[:PARITY_CODE_LENGTH])
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError):
        return None


def _probe_address(value):
    if type(value) is not str or '%' in value:
        raise ValueError('not an unscoped literal address')
    addr = trusted_address(value.strip())
    if (addr.is_unspecified or addr.is_multicast or addr.is_link_local
            or getattr(addr, 'ipv4_mapped', None) is not None):
        raise ValueError('unsupported address')
    # The shipped host always reserves a 127.0.0.1 listener first.
    if addr.is_loopback and addr != ipaddress.ip_address('127.0.0.1'):
        raise ValueError('unsupported loopback address')
    return addr

def _abort_writer(writer):
    transport = getattr(writer, 'transport', None)
    if transport is not None:
        transport.abort()

async def tcp_check(address, port, role, trusted, user_requested, *, timeout=2.0):
    """Exactly one requested private numeric TCP connection, zero payload."""
    if role not in ('host','guest'):
        return TcpResult('bad-selection')
    if role == 'host':
        return TcpResult('host-local-only')
    if user_requested is not True:
        return TcpResult('tcp-not-requested')
    if type(port) is not int or not 1 <= port <= 65535:
        return TcpResult('bad-port')
    if type(timeout) not in (int,float) or not 0 < timeout <= 2.0:
        return TcpResult('tcp-other-error')
    try:
        addr = _probe_address(address)
    except (TypeError, ValueError):
        return TcpResult('bad-address')
    if not addr.is_loopback and trusted is not True:
        return TcpResult('trust-required')
    writer = None
    started = time.monotonic()
    try:
        async with asyncio.timeout(timeout):
            _, writer = await asyncio.open_connection(
                str(addr), port, family=socket.AF_INET if addr.version == 4 else socket.AF_INET6,
                flags=socket.AI_NUMERICHOST)
        ms = round((time.monotonic() - started) * 1000)
        return TcpResult('tcp-accepted', addr.is_loopback, max(0,min(ms,3000)))
    except (TimeoutError, OSError) as exc:
        return TcpResult(tcp_error_code(exc), addr.is_loopback)
    finally:
        if writer is not None:
            try:
                writer.close()
                await asyncio.wait_for(writer.wait_closed(), .5)
            except asyncio.CancelledError:
                _abort_writer(writer)
                raise
            except (TimeoutError, OSError):
                _abort_writer(writer)

async def diagnose(game, role, reverse_alpha=False, address='', trusted=False,
                   tcp_requested=False, port=38765):
    local = await asyncio.to_thread(local_preflight, game, role, reverse_alpha)
    parity = None
    if local.code=='local-compatible' and local.manifest=='manifest-matches':
        parity = await asyncio.to_thread(public_parity_codes, reverse_alpha)
    tcp = await tcp_check(address, port, role, trusted, tcp_requested)
    return Report(role if role in ('host','guest') else '?', reverse_alpha is True, local, tcp, parity)

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role', choices=('host','guest'))
    parser.add_argument('--game', required=True)
    parser.add_argument('--address', default='')
    parser.add_argument('--port', type=int, default=38765)
    parser.add_argument('--trusted-private-network', action='store_true')
    parser.add_argument('--reverse-alpha', action='store_true')
    parser.add_argument('--tcp-check', action='store_true',
                        help='Explicitly test this single private host address and port; no login')
    args=parser.parse_args(argv)
    report=asyncio.run(diagnose(args.game,args.role,args.reverse_alpha,args.address,
                                args.trusted_private_network,args.tcp_check,args.port))
    print(render_report(report))
    return 0 if (report.local.code == 'local-compatible' and
        report.local.manifest == 'manifest-matches' and
        report.tcp.code in ('host-local-only','tcp-not-requested','tcp-accepted')) else 1

if __name__ == '__main__':
    raise SystemExit(main())
