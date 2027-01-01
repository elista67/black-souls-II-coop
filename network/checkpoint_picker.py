"""Read-only, bounded host checkpoint picker. No native save decoding or network."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
from checkpoint_repo import (CheckpointRepository,CheckpointError,CheckpointVersionError,
                             CheckpointPathError,GEN,checkpoint_local_path,checkpoint_directory)
from story_progress_rules import STORY_RULES,story_rules
from expanded_progress_rules import LEGACY_BUILD_PROFILE,validate_build_profile

PAGE_SIZE=20
MAX_GENERATIONS=1000
MAX_DIRECTORY_ENTRIES=10000
NEW_LABEL='0. Новая игра / New session'
MESSAGES={
    'invalid_id':'Неверное имя кооп-сейва / Invalid checkpoint ID',
    'missing':'Кооп-сейв не найден / Co-op checkpoint not found',
    'incomplete':'Сохранение не завершено / Checkpoint not committed',
    'damaged':'Сохранение повреждено или неполное / Checkpoint is damaged or incomplete',
    'unsupported':'Сохранение другой версии / Unsupported checkpoint version',
    'changed':'Сохранение изменилось. Обнови список / Checkpoint changed. Refresh list',
    'unavailable':'Нет доступа к папке сохранений / Checkpoint folder unavailable',
    'unsafe':'Небезопасный путь / Unsafe checkpoint path',
}
class CheckpointSelectionError(ValueError):
    def __init__(self,code):
        self.code=code
        super().__init__(MESSAGES[code])

@dataclass(frozen=True)
class CheckpointChoice:
    generation:str
    timestamp_local:str
    map_id:int
    x:int
    y:int
    legacy:bool
    fingerprint:str
    @property
    def label(self):
        legacy=' | Legacy' if self.legacy else ''
        return f'{self.timestamp_local} | Карта {self.map_id} / Map {self.map_id} | X:{self.x} Y:{self.y}{legacy} | {self.generation}'

@dataclass(frozen=True)
class CheckpointIndex:
    work:Path
    generations:tuple
    truncated:bool=False
    build_profile:str=LEGACY_BUILD_PROFILE
    build_binding:object=None

@dataclass(frozen=True)
class CheckpointPage:
    choices:tuple
    skipped:tuple
    offset:int
    next_offset:int|None

def manifest_fingerprint(manifest):
    # Detect changed local files after selection; not an authentication signature.
    raw=json.dumps(manifest,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
    return hashlib.sha256(raw).hexdigest()

def _repo(work,build_profile=LEGACY_BUILD_PROFILE,build_binding=None):
    try:
        folder=checkpoint_local_path(work)
        if folder.exists() and not folder.is_dir():raise CheckpointSelectionError('unavailable')
        return CheckpointRepository(checkpoint_directory(folder,build_profile,build_binding),story_rules(build_profile),create=False,
                                    build_profile=build_profile,build_binding=build_binding)
    except CheckpointPathError as exc:raise CheckpointSelectionError('unsafe') from exc
    except (CheckpointVersionError,ValueError) as exc:raise CheckpointSelectionError('unsupported') from exc
    except OSError as exc:raise CheckpointSelectionError('unavailable') from exc

def index_checkpoints(work,*,build_profile=LEGACY_BUILD_PROFILE,build_binding=None):
    """Freeze candidate IDs for every page; do not read ordinary save files."""
    repo=_repo(work,build_profile,build_binding)
    ids=set();truncated=False
    try:
        if checkpoint_local_path(repo.root)!=repo.root:raise CheckpointPathError('checkpoint repository changed')
        if not repo.root.exists():return CheckpointIndex(repo.root.parent,(),build_profile=build_profile,build_binding=build_binding)
        with os.scandir(repo.root) as scan:
            for i,entry in enumerate(scan):
                if i>=MAX_DIRECTORY_ENTRIES:
                    truncated=True;break
                # Incomplete triplets are counted, but never exposed as choices.
                name=entry.name
                gen=next((name[:-len(s)] for s in ('.json','.tsv','.rvdata2') if name.endswith(s)),None)
                if gen is not None and GEN.fullmatch(gen):ids.add(gen)
    except CheckpointPathError as exc:raise CheckpointSelectionError('unsafe') from exc
    except OSError as exc:raise CheckpointSelectionError('unavailable') from exc
    ordered=tuple(sorted(ids,reverse=True))
    return CheckpointIndex(repo.root.parent,ordered[:MAX_GENERATIONS],truncated or len(ordered)>MAX_GENERATIONS,build_profile,build_binding)

def verify_checkpoint_choice(work,generation,fingerprint=None,*,build_profile=LEGACY_BUILD_PROFILE,build_binding=None):
    if not isinstance(generation,str) or not GEN.fullmatch(generation):raise CheckpointSelectionError('invalid_id')
    try:stamp=datetime.strptime(generation.split('-')[1],'%Y%m%d%H%M%S').strftime('%d.%m.%Y %H:%M:%S')
    except ValueError as exc:raise CheckpointSelectionError('invalid_id') from exc
    repo=_repo(work,build_profile,build_binding)
    try:
        if not repo.path(generation,'.json').is_file():
            companions=any(repo.path(generation,s).is_file() for s in ('.tsv','.rvdata2'))
            raise CheckpointSelectionError('incomplete' if companions else 'missing')
        value=repo.load(generation)
        proof=manifest_fingerprint(value)
        if fingerprint is not None and proof!=fingerprint:raise CheckpointSelectionError('changed')
        return CheckpointChoice(generation,stamp,value['map_id'],value['x'],value['y'],
                                set(value['world'])!=set(story_rules(build_profile)),proof)
    except CheckpointSelectionError:
        if fingerprint is not None:raise CheckpointSelectionError('changed') from None
        raise
    except CheckpointPathError as exc:raise CheckpointSelectionError('changed' if fingerprint is not None else 'unsafe') from exc
    except CheckpointVersionError as exc:raise CheckpointSelectionError('changed' if fingerprint is not None else 'unsupported') from exc
    except (CheckpointError,OSError) as exc:raise CheckpointSelectionError('changed' if fingerprint is not None else 'damaged') from exc

def checkpoint_page(index,offset=0):
    if type(offset) is not int or not 0<=offset<=len(index.generations):raise ValueError('invalid checkpoint page')
    choices=[];skipped={}
    for gen in index.generations[offset:offset+PAGE_SIZE]:
        try:choices.append(verify_checkpoint_choice(index.work,gen,build_profile=index.build_profile,build_binding=index.build_binding))
        except CheckpointSelectionError as exc:skipped[exc.code]=skipped.get(exc.code,0)+1
    end=offset+PAGE_SIZE
    return CheckpointPage(tuple(choices),tuple(sorted(skipped.items())),offset,end if end<len(index.generations) else None)

def page_status(index,page):
    parts=[f'Проверено / Verified: {len(page.choices)}']
    if not page.choices:parts.append('На этой странице нет доступных сохранений коопа / No valid co-op checkpoints on this page')
    for code,n in page.skipped:parts.append(f'{MESSAGES[code]}: {n}')
    if index.truncated:parts.append('Список ограничен. Ручной ввод доступен / List limited; manual ID available')
    return ' | '.join(parts)