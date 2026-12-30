"""Versioned JSON-lines transport for the BS2 co-op prototype."""
import asyncio
import json

VERSION = 2
SMALL_FRAME = 4096
SNAPSHOT_FRAME = 8192
MAX_FRAME = 65536
LARGE_TYPES = frozenset(('guest_bag_offer','guest_bag_update','guest_bag_status','solo_finish','reverse_offer_bag','reverse_bag_status','reverse_settle_host','reverse_settle_guest','reverse_result_host','reverse_result_guest','reverse_escape_report','reverse_escape_result','reverse_partial_reward_host','reverse_partial_reward_guest','reverse_partial_death_finish','reverse_partial_reward_result','reverse_owner_escape_report','reverse_owner_rejoin_prepare','reverse_host_only_owner_confirm','reverse_host_only_finish','reverse_current_bag'))

class ProtocolError(ValueError):
    pass

def _frame_limit(kind, allow_snapshot):
    if kind in LARGE_TYPES:
        return MAX_FRAME
    if allow_snapshot and kind == 'snapshot':
        return SNAPSHOT_FRAME
    return SMALL_FRAME

async def receive(reader, *, allow_snapshot=False):
    try:
        raw = await reader.readline()
    except (ValueError, asyncio.LimitOverrunError) as exc:
        raise ProtocolError('frame too large') from exc
    if not raw:
        return None
    if len(raw) > MAX_FRAME or not raw.endswith(b'\n'):
        raise ProtocolError('invalid frame size')
    try:
        value = json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ProtocolError('invalid JSON') from exc
    if not isinstance(value, dict) or not isinstance(value.get('type'), str):
        raise ProtocolError('message must be an object with a type')
    if len(raw)>_frame_limit(value['type'],allow_snapshot):
        raise ProtocolError('frame exceeds message type limit')
    return value

async def send(writer, value, *, allow_snapshot=False):
    raw = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8') + b'\n'
    limit=_frame_limit(value.get('type'),allow_snapshot)
    if len(raw)>limit:
        raise ProtocolError('outgoing frame too large')
    writer.write(raw)
    await asyncio.wait_for(writer.drain(), 3)

def integer(value, lo, hi):
    return type(value) is int and lo <= value <= hi

def position(msg):
    fields = {'map_id': (1, 999999), 'x': (0, 99999), 'y': (0, 99999), 'seq': (0, 2**53-1)}
    if any(not integer(msg.get(k), *bounds) for k, bounds in fields.items()):
        raise ProtocolError('invalid position or sequence')
    if not integer(msg.get('direction'), 2, 8) or msg['direction'] not in (2, 4, 6, 8):
        raise ProtocolError('invalid direction')
    return {k: msg[k] for k in (*fields, 'direction')}
