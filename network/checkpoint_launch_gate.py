"""Private observation/pin helper; never grants permission to start a full game."""
import hashlib
import os
import stat
from pathlib import Path
from archive_profile import FULL_1_4,classify_archive_hashes
from checkpoint_binding import from_archive_profile,profile_checkpoint_environment
from checkpoint_repo import checkpoint_local_path,checkpoint_directory,CheckpointRepository
from checkpoint_picker import verify_checkpoint_choice,manifest_fingerprint,CheckpointSelectionError
from story_progress_rules import story_rules

def _archive_witness(info):
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or
            getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0) or
            not 0<info.st_size<=1024**3):
        raise ValueError('unsafe/missing archive')
    return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns,info.st_nlink)

def _cross_handle_identity(witness):
    # Windows path lstat and handle fstat may report different ctime semantics.
    # Retain exact ctime independently for path->path and handle->handle checks.
    return witness[:4]+witness[5:]

def _digest_regular(path):
    path=checkpoint_local_path(path)
    expected=_archive_witness(path.lstat())
    remaining=expected[2]
    h=hashlib.sha256()
    with path.open('rb') as f:
        handle_expected=_archive_witness(os.fstat(f.fileno()))
        if _cross_handle_identity(handle_expected)!=_cross_handle_identity(expected):
            raise ValueError('archive changed before verification')
        while remaining:
            chunk=f.read(min(262144,remaining))
            if not chunk:raise ValueError('archive shortened during verification')
            if len(chunk)>remaining:raise ValueError('archive grew during verification')
            h.update(chunk);remaining-=len(chunk)
        if f.read(1):raise ValueError('archive grew during verification')
        if _archive_witness(os.fstat(f.fileno()))!=handle_expected:
            raise ValueError('archive changed during verification')
    if checkpoint_local_path(path)!=path or _archive_witness(path.lstat())!=expected:
        raise ValueError('archive path changed during verification')
    return h.hexdigest()

def observe_full_checkpoint_binding(game,session_digest,reverse_alpha):
    game=checkpoint_local_path(game)
    # Exact actual files, not a manifest or caller-supplied archive hash.
    patched=checkpoint_local_path(game/'Game.rgss3a')
    backup=checkpoint_local_path(game/'Game.rgss3a.original.bak')
    pair=(patched,backup)
    before=tuple(_archive_witness(p.lstat()) for p in pair)
    profile=classify_archive_hashes(_digest_regular(patched),_digest_regular(backup))
    if any(checkpoint_local_path(p)!=p for p in pair) or tuple(_archive_witness(p.lstat()) for p in pair)!=before:
        raise ValueError('archive pair changed during verification')
    if profile is not FULL_1_4:raise ValueError('full archive pair required')
    return from_archive_profile(profile,session_digest,reverse_alpha)

def private_full_resume_pin(game,work,generation,fingerprint,session_digest,reverse_alpha):
    game=checkpoint_local_path(game);work=checkpoint_local_path(work)
    if game==work or game in work.parents or work in game.parents:
        raise ValueError('isolated work folder required')
    if not isinstance(fingerprint,str) or len(fingerprint)!=64:
        raise ValueError('selected checkpoint fingerprint required')
    binding=observe_full_checkpoint_binding(game,session_digest,reverse_alpha)
    choice=verify_checkpoint_choice(work,generation,fingerprint,build_profile=binding.profile_id,build_binding=binding)
    repo=CheckpointRepository(checkpoint_directory(work,binding.profile_id,binding),
        story_rules(binding.profile_id),create=False,build_profile=binding.profile_id,build_binding=binding)
    value=repo.load(generation)
    if manifest_fingerprint(value)!=choice.fingerprint:raise CheckpointSelectionError('changed')
    env=profile_checkpoint_environment(binding)
    env.update(BS2_COOP_CHECKPOINT_DIR=str(repo.root),BS2_COOP_RESUME_GENERATION=generation,
        BS2_COOP_RESUME_ENGINE_SHA256=value['engine_sha256'],
        BS2_COOP_RESUME_ENGINE_SIZE=str(value['engine_size']),
        BS2_COOP_RESUME_META_SHA256=value['metadata_sha256'])
    return binding,value,env
