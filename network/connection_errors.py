"""Typed, bounded local diagnostic codes; never forward untrusted raw reasons."""
import errno
from protocol import ProtocolError

# Known v2 server reasons. They are claims supplied by the endpoint, not
# authentication of its identity. Match the complete string and error type.
JOIN_REASONS = {
    'protocol version mismatch; send hello first': 'game-protocol-mismatch',
    'game/mod build mismatch': 'game-build-mismatch',
    'session role mismatch': 'game-role-mismatch',
    'incorrect session password': 'game-password-rejected',
    'invalid resume token': 'game-resume-invalid',
    'resume token unknown or player already connected': 'game-resume-unknown-or-connected',
    'session full; disconnected players reserve their slots': 'game-full',
    'name must be 1?24 printable characters': 'game-name-invalid',
}
SAFE_REASONS = {
    **{code: reason for reason, code in JOIN_REASONS.items()},
    'game-response-invalid': 'connection refused',
    'game-closed-required': 'the selected game is still running or another operation is active; close the game and retry',
    'game-process-check-failed': 'could not verify whether the selected game is closed; no operation performed',
    'game-bridge-stopped': 'the network bridge stopped; the game is still open; close it manually before restarting',
    'game-handshake-timeout': 'game handshake timed out',
    'game-disconnected': 'game disconnected during handshake',
    'tcp-refused': 'TCP connection refused',
    'tcp-timeout': 'TCP connection timed out',
    'tcp-unreachable': 'TCP endpoint unreachable',
    'tcp-other-error': 'TCP connection failed',
    'host-bind-address-unavailable': 'host bind address unavailable',
    'host-bind-port-in-use': 'host bind port in use',
    'host-bind-other-error': 'host bind failed',
    'manifest-unavailable': 'installed co-op version unknown; close the game and use Install/update or a clean disposable copy',
    'manifest-role-mismatch': 'installed co-op role differs; choose the correct game copy',
    'manifest-version-mismatch': 'installed co-op version differs; close the game and use Install/update',
    'manifest-content-mismatch': 'installed co-op scripts differ; close the game and use Install/update or a clean disposable copy',
}

class ConnectionFailure(ProtocolError):
    """Preserve ProtocolError compatibility; expose only known safe codes."""
    def __init__(self, code):
        if code not in SAFE_REASONS:
            code = 'game-response-invalid'
        self.code = code
        super().__init__(SAFE_REASONS[code])

def join_error_code(response):
    if (type(response) is dict and set(response) == {'type', 'reason'}
            and response['type'] == 'error' and type(response['reason']) is str):
        return JOIN_REASONS.get(response['reason'], 'game-response-invalid')
    return 'game-response-invalid'

def tcp_error_code(exc):
    if isinstance(exc, TimeoutError):
        return 'tcp-timeout'
    if isinstance(exc, OSError):
        # Windows and POSIX codes map to the same neutral explanation.
        numbers = {exc.errno, getattr(exc, 'winerror', None)}
        if isinstance(exc, ConnectionRefusedError) or numbers & {errno.ECONNREFUSED, 10061}:
            return 'tcp-refused'
        if numbers & {errno.ETIMEDOUT, 10060}:
            return 'tcp-timeout'
        if numbers & {errno.ENETUNREACH, errno.EHOSTUNREACH, 10051, 10065}:
            return 'tcp-unreachable'
    return 'tcp-other-error'

def bind_error_code(exc):
    if isinstance(exc, OSError):
        numbers = {exc.errno, getattr(exc, 'winerror', None)}
        if numbers & {errno.EADDRINUSE, 10048}:
            return 'host-bind-port-in-use'
        if numbers & {errno.EADDRNOTAVAIL, 10049}:
            return 'host-bind-address-unavailable'
    return 'host-bind-other-error'
