"""Exact archive identities; full_1_4 is a classification-only candidate.

Never derive qualification from a manifest, command flag, version string or
user-supplied digest. Old three-field manifests implicitly bind legacy_17.
"""
from dataclasses import dataclass
import re
import hashlib

@dataclass(frozen=True)
class ArchiveProfile:
    profile_id: str
    pristine_sha256: str
    patched_sha256: str
    launch_qualified: bool

LEGACY_17=ArchiveProfile('legacy_17',
    '7300a583afbf5227b634575de83abfb4c11d6e0105c6581755a4ea919c9d633b',
    'cd567d0adf19f2bc90f69ee322ab9ed4a6b6e96dd323b215e7e0fcd8432d2182',True)
FULL_1_4=ArchiveProfile('full_1_4',
    'ed833c944fa3868c17182b6f88ac95b3fe2702ff6aaa4ad4918b6b2946122f61',
    'eab89a58fa33853c4f14c72d89bb4608ed2b34905fc7f687ba8562ef236b29a9',False)
PROFILES=(LEGACY_17,FULL_1_4)

def _valid_sha(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None

def classify_pristine_sha256(pristine_sha256):
    if not _valid_sha(pristine_sha256):raise ValueError('invalid archive digest')
    for p in PROFILES:
        if p.pristine_sha256==pristine_sha256:return p
    raise ValueError('unknown pristine game archive')

def classify_archive_hashes(patched_sha256,backup_sha256=None):
    """Classify exact loader output; only legacy preserves absent-backup rule."""
    if not _valid_sha(patched_sha256):raise ValueError('invalid archive digest')
    if backup_sha256 is not None and not _valid_sha(backup_sha256):
        raise ValueError('invalid backup digest')
    for p in PROFILES:
        if patched_sha256!=p.patched_sha256:continue
        if backup_sha256 is None and p is FULL_1_4:
            raise ValueError('full candidate requires exact pristine backup')
        if backup_sha256 is not None and backup_sha256!=p.pristine_sha256:
            raise ValueError('archive backup does not match profile')
        return p
    raise ValueError('unknown patched game archive')

def require_launch_profile(profile):
    # Identity rather than a user-supplied dataclass or truthy attribute.
    if profile is not LEGACY_17:raise ValueError('game archive profile is not launch qualified')
    return profile

def manifest_profile_binding(profile):
    if not any(profile is p for p in PROFILES):raise ValueError('unknown archive profile')
    return {'id':profile.profile_id,'pristine_sha256':profile.pristine_sha256,
            'patched_sha256':profile.patched_sha256}

def bind_install_manifest(manifest,profile,role):
    """Validate binding against *already verified* archive and requested role.

    This checks metadata only. File hashes/version remain caller checks.
    A recognized full candidate binding is never a launch authorization.
    """
    if type(role) is not str or role not in ('host','guest'):
        raise ValueError('invalid role')
    if type(manifest) is not dict or set(manifest) not in (
        {'role','version','files'}, {'role','version','files','archive_profile'}):
        raise ValueError('invalid install manifest')
    if manifest['role']!=role:raise ValueError('role mismatch')
    expected=manifest_profile_binding(profile)
    if 'archive_profile' not in manifest:
        if profile is not LEGACY_17:raise ValueError('explicit archive profile binding required')
    elif type(manifest['archive_profile']) is not dict or manifest['archive_profile']!=expected:
        raise ValueError('archive profile manifest mismatch')
    return profile


def profile_session_build_id(profile,build_tag,reverse_alpha=False,reverse_build_tag=b':reverse-alpha-checkpoint-v1'):
    """Canonical identity digest only; it confers no launch qualification."""
    if not any(profile is p for p in PROFILES):raise ValueError('unknown archive profile')
    if type(build_tag) is not bytes or not build_tag or type(reverse_alpha) is not bool:
        raise ValueError('invalid session digest parameters')
    if reverse_build_tag!=b':reverse-alpha-checkpoint-v1' or type(reverse_build_tag) is not bytes:
        raise ValueError('invalid reverse build tag')
    suffix=b':' if profile is LEGACY_17 else b':profile:full_1_4:'
    return hashlib.sha256(build_tag+(reverse_build_tag if reverse_alpha else b'')+suffix+profile.patched_sha256.encode('ascii')).hexdigest()
