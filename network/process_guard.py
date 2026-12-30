"""Own one local game operation; never terminate a game process."""
import asyncio
import hashlib
import os
from contextlib import contextmanager
from pathlib import Path

from connection_errors import ConnectionFailure


def _image_key(path):
    return os.path.normcase(os.path.abspath(os.fspath(path)))


def game_is_running(executable):
    """Detect the exact selected image, not all games with the same filename.

    Windows only: native RGSS is Windows software. Inability to verify a
    matching process fails closed rather than treating an unknown process as
    safe to update. No handles grant mutation or termination privileges.
    """
    if os.name!='nt':return False
    import ctypes
    from ctypes import wintypes as w
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    class ProcessEntry(ctypes.Structure):
        _fields_=[('size',w.DWORD),('usage',w.DWORD),('pid',w.DWORD),
                  ('heap',ctypes.c_size_t),('module',w.DWORD),('threads',w.DWORD),
                  ('parent',w.DWORD),('priority',w.LONG),('flags',w.DWORD),
                  ('exe',w.WCHAR*260)]
    snapshot=kernel.CreateToolhelp32Snapshot
    snapshot.argtypes=(w.DWORD,w.DWORD);snapshot.restype=w.HANDLE
    first=kernel.Process32FirstW;next_=kernel.Process32NextW
    for fn in (first,next_):fn.argtypes=(w.HANDLE,ctypes.POINTER(ProcessEntry));fn.restype=w.BOOL
    open_process=kernel.OpenProcess
    open_process.argtypes=(w.DWORD,w.BOOL,w.DWORD);open_process.restype=w.HANDLE
    query=kernel.QueryFullProcessImageNameW
    query.argtypes=(w.HANDLE,w.DWORD,w.LPWSTR,ctypes.POINTER(w.DWORD));query.restype=w.BOOL
    close=kernel.CloseHandle;close.argtypes=(w.HANDLE,);close.restype=w.BOOL
    image=_image_key(executable);name=Path(executable).name.casefold()
    snap=snapshot(2,0) # TH32CS_SNAPPROCESS
    if snap in (None,ctypes.c_void_p(-1).value):raise ConnectionFailure('game-process-check-failed')
    try:
        entry=ProcessEntry();entry.size=ctypes.sizeof(entry)
        if not first(snap,ctypes.byref(entry)):raise ConnectionFailure('game-process-check-failed')
        while True:
            if entry.exe.casefold()==name:
                process=open_process(0x1000,False,entry.pid) # PROCESS_QUERY_LIMITED_INFORMATION
                if not process:
                    if ctypes.get_last_error()!=87:raise ConnectionFailure('game-process-check-failed')
                    # ERROR_INVALID_PARAMETER: the enumerated PID already vanished.
                else:
                    try:
                        buf=ctypes.create_unicode_buffer(32768);size=w.DWORD(len(buf))
                        if not query(process,0,buf,ctypes.byref(size)):
                            raise ConnectionFailure('game-process-check-failed')
                        if _image_key(buf.value)==image:return True
                    finally:close(process)
            if not next_(snap,ctypes.byref(entry)):
                if ctypes.get_last_error()!=18:raise ConnectionFailure('game-process-check-failed')
                return False
    finally:close(snap)


@contextmanager
def _operation_lock(folder):
    """Unique per-copy mutex lifetime, no persistent lock file or stale PID."""
    if os.name!='nt':
        yield;return
    import ctypes
    from ctypes import wintypes as w
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    create=kernel.CreateMutexW
    create.argtypes=(ctypes.c_void_p,w.BOOL,w.LPCWSTR);create.restype=w.HANDLE
    close=kernel.CloseHandle;close.argtypes=(w.HANDLE,);close.restype=w.BOOL
    key=hashlib.sha256(_image_key(folder).encode('utf-8')).hexdigest()
    ctypes.set_last_error(0)
    handle=create(None,False,'Local\\BS2Coop-'+key)
    error=ctypes.get_last_error()
    if not handle:raise ConnectionFailure('game-process-check-failed')
    try:
        if error==183:raise ConnectionFailure('game-closed-required') # ERROR_ALREADY_EXISTS
        yield
    finally:close(handle)


@contextmanager
def guard_operation(folder):
    """Serialize mod-controlled operations and reject an already running game."""
    # Reject UNC, mapped-remote, and reparse components BEFORE resolving a
    # user-selected path; preflight must not traverse remote filesystems.
    from checkpoint_repo import checkpoint_local_path
    try:folder=checkpoint_local_path(folder)
    except (ValueError,OSError):raise ConnectionFailure('game-process-check-failed') from None
    with _operation_lock(folder):
        if game_is_running(folder/'Game.exe'):raise ConnectionFailure('game-closed-required')
        yield


async def guard_game(process, bridge_task, poll_interval=0.10):
    """Return only for actual game exit; surface premature bridge stop safely."""
    try:
        while process.poll() is None:
            if bridge_task.done():
                # Retrieve the exception to suppress an unobserved task warning;
                # do not expose raw exception content to a UI or a log.
                if not bridge_task.cancelled():bridge_task.exception()
                if process.poll() is None:raise ConnectionFailure('game-bridge-stopped')
                break
            await asyncio.sleep(poll_interval)
        return process.returncode
    finally:
        if not bridge_task.done():bridge_task.cancel()
        await asyncio.gather(bridge_task,return_exceptions=True)
