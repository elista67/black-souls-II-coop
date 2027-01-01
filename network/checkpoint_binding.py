
"""Profile identity for private full-build checkpoint metadata.

This value is not a launch approval or an archive observation. Construct a
launch pin only after the actual local archive pair has been verified.
"""
from dataclasses import dataclass
from archive_profile import LEGACY_17,FULL_1_4,PROFILES,profile_session_build_id
from expanded_progress_rules import (LEGACY_BUILD_PROFILE,FULL_BUILD_PROFILE,
    FULL_ORIGINAL_SHA,FULL_PATCHED_CANDIDATE_SHA,validate_build_profile)

LEGACY_ORIGINAL_SHA='7300a583afbf5227b634575de83abfb4c11d6e0105c6581755a4ea919c9d633b'
LEGACY_PATCHED_SHA='cd567d0adf19f2bc90f69ee322ab9ed4a6b6e96dd323b215e7e0fcd8432d2182'
FULL_CHECKPOINT_SCHEMA=2
FULL_ENGINE_MARKER=b'BS2COOPENGINE2'
FULL_NATIVE_META='BS2CHECKPOINT2'
PROFILE_ENV_KEYS=('BS2_COOP_BUILD_PROFILE','BS2_COOP_BUILD_ARCHIVE_SHA','BS2_COOP_BUILD_ORIGINAL_SHA',
                  'BS2_COOP_SESSION_BUILD_ID','BS2_COOP_RESUME_META_SHA256')
MANIFEST_BUILD_FIELDS=('build_profile','pristine_sha256','patched_sha256','session_build_id')

def expected_session_digest(profile,patched_digest,reverse_alpha):
    """Actual exact v0.51 session digest; legacy formula must not change."""
    validate_build_profile(profile)
    if type(reverse_alpha) is not bool:raise ValueError('invalid reverse flag')
    # Import lazily; portable_session imports checkpoint_repo (and this module).
    from portable_session import BUILD_TAG,REVERSE_BUILD_TAG
    record=LEGACY_17 if profile==LEGACY_BUILD_PROFILE else FULL_1_4
    if record.patched_sha256!=patched_digest:raise ValueError('unexpected patched archive digest')
    return profile_session_build_id(record,BUILD_TAG,reverse_alpha,REVERSE_BUILD_TAG)

@dataclass(frozen=True)
class CheckpointBuildBinding:
    profile_id:str
    pristine_sha256:str
    patched_sha256:str
    session_build_id:str
    reverse_alpha:bool
    def __post_init__(self):
        profile=validate_build_profile(self.profile_id)
        expected=(LEGACY_ORIGINAL_SHA,LEGACY_PATCHED_SHA) if profile==LEGACY_BUILD_PROFILE else (FULL_ORIGINAL_SHA,FULL_PATCHED_CANDIDATE_SHA)
        if (type(self.pristine_sha256) is not str or type(self.patched_sha256) is not str or
                (self.pristine_sha256,self.patched_sha256)!=expected or
                type(self.session_build_id) is not str or self.session_build_id!=expected_session_digest(profile,self.patched_sha256,self.reverse_alpha)):
            raise ValueError('checkpoint build binding does not match exact profile/digest')
    @property
    def manifest_fields(self):
        return dict(zip(MANIFEST_BUILD_FIELDS,self.header_fields))
    @property
    def header_fields(self):
        return (self.profile_id,self.pristine_sha256,self.patched_sha256,self.session_build_id)
    @property
    def engine_header(self):
        if self.profile_id!=FULL_BUILD_PROFILE:raise ValueError('legacy checkpoint has no full envelope')
        return FULL_ENGINE_MARKER+b'\t'+b'\t'.join(s.encode('ascii') for s in self.header_fields)+b'\n'

def from_archive_profile(profile,session_digest,reverse_alpha):
    """Bind immutable archive classification to its selected session digest."""
    if not any(profile is record for record in PROFILES):raise ValueError("unrecognized archive classification")
    return CheckpointBuildBinding(profile.profile_id,profile.pristine_sha256,
                                  profile.patched_sha256,session_digest,reverse_alpha)

def require_full_binding(profile,binding):
    if validate_build_profile(profile)!=FULL_BUILD_PROFILE or type(binding) is not CheckpointBuildBinding or binding.profile_id!=profile:
        raise ValueError('explicit full build binding required')
    return binding

def full_checkpoint_basename(binding):
    binding=require_full_binding(FULL_BUILD_PROFILE,binding)
    return 'checkpoints-full_1_4-reverse' if binding.reverse_alpha else 'checkpoints-full_1_4'

def profile_checkpoint_environment(binding):
    binding=require_full_binding(FULL_BUILD_PROFILE,binding)
    return dict(BS2_COOP_BUILD_PROFILE=binding.profile_id,
        BS2_COOP_BUILD_ARCHIVE_SHA=binding.patched_sha256,
        BS2_COOP_BUILD_ORIGINAL_SHA=binding.pristine_sha256,
        BS2_COOP_SESSION_BUILD_ID=binding.session_build_id)

def clear_profile_checkpoint_environment(env):
    for key in PROFILE_ENV_KEYS:env.pop(key,None)

