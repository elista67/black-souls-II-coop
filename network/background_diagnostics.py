"""Optional read-only local game-update diagnostic; never controls windows or network."""
import argparse
import os
import re
import stat
import time
from dataclasses import dataclass
from pathlib import Path
from connection_diagnostics import _local_folder, _checked_file, _safe_stat, LocalUnsafe

MAX_SIZE=160
MAX_COUNTER=2**53-1
FRESH_NS=3_000_000_000
MOD_FILE=Path('Mods')/'bs2_coop_probe'/'engine-heartbeat.tsv'
ROW=re.compile(rb'BS2BG1\t([a-z0-9]{1,32})\t([0-9]{1,16})\t([0-9]{1,16})\t([0-9]{1,16})\t(map|battle|menu|title|preview|other)\n')

@dataclass(frozen=True)
class Sample:
    epoch: str
    gfx: int
    map_updates: int
    battle_updates: int
    scene: str
    stamp: int

@dataclass(frozen=True)
class Report:
    status: str
    scene: str = 'other'
    completed: int = 0

def parse(row, stamp):
    if not isinstance(row,bytes) or len(row)>MAX_SIZE:
        return None
    match=ROW.fullmatch(row)
    if not match:
        return None
    epoch,*values,scene=match.groups()
    counters=list(map(int,values))
    if not all(0<=v<=MAX_COUNTER for v in counters):
        return None
    return Sample(epoch.decode('ascii'),*counters,scene.decode('ascii'),stamp)

def _metadata(info):
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or not 1<=info.st_size<=MAX_SIZE
            or getattr(info,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise LocalUnsafe('unsafe heartbeat')
    return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns

def sample(game, now_ns=None):
    """Bounded local read. No labels/paths or native file bytes returned to CLI."""
    try:
        # Reject UNC, remote drives, unsafe ancestors and junction/symlink files.
        folder=_local_folder(game)
        path=_checked_file(folder,MOD_FILE,MAX_SIZE)
        before=_metadata(_safe_stat(path))
        now=time.time_ns() if now_ns is None else now_ns
        if not 0<=now-before[3]<FRESH_NS:
            return None
        with path.open('rb') as f:
            if _metadata(os.fstat(f.fileno()))!=before:
                return None
            row=f.read(MAX_SIZE+1)
            if _metadata(os.fstat(f.fileno()))!=before or len(row)!=before[2]:
                return None
        if _metadata(_safe_stat(path))!=before:
            return None
        return parse(row,before[3])
    except (OSError,ValueError,TypeError):
        return None

def classify(first,second):
    if first is None or second is None:
        return Report('insufficient-samples')
    if first.epoch!=second.epoch or second.stamp<first.stamp:
        return Report('runtime-changed')
    deltas=(second.gfx-first.gfx,second.map_updates-first.map_updates,second.battle_updates-first.battle_updates)
    if min(deltas)<0:
        return Report('runtime-changed')
    if second.stamp==first.stamp or deltas[0]<=0:
        return Report('no-new-update')
    if first.scene==second.scene=='map' and deltas[1]>0:
        return Report('map-progress',second.scene,deltas[1])
    if first.scene==second.scene=='battle' and deltas[2]>0:
        return Report('battle-progress',second.scene,deltas[2])
    return Report('graphics-only',second.scene,deltas[0])

def observe(game,seconds=2.0,*,sleep=time.sleep,reader=sample):
    if not isinstance(seconds,(int,float)) or not 1<=seconds<=5:
        raise ValueError('sample interval must be 1..5 seconds')
    first=reader(game)
    sleep(seconds)
    return classify(first,reader(game))

MESSAGES={
    'insufficient-samples':('Нет двух свежих замеров. Возможно, монитор выключен, игра закрыта, медленно обновляется или остановлена.',
                            'No two fresh samples. Monitor may be disabled, game closed, slow or paused.'),
    'runtime-changed':('Между замерами игровой процесс или данные изменились. Повтори проверку.',
                       'Runtime or samples changed; repeat the check.'),
    'no-new-update':('Новых завершённых обновлений графики между замерами не замечено. Причина неизвестна.',
                     'No new completed graphics updates observed. Cause unknown.'),
    'map-progress':('Обнаружены завершённые обновления сцены карты.',
                    'Completed map scene updates observed.'),
    'battle-progress':('Обнаружены завершённые обновления сцены обычного боя.',
                       'Completed native battle scene updates observed.'),
    'graphics-only':('Графика обновляется, но работа карты или обычного боя этим замером не подтверждена.',
                     'Graphics updates observed; map or native battle progression not verified.'),
}
def render(report):
    result=' / '.join(MESSAGES.get(report.status,MESSAGES['insufficient-samples']))
    if report.status in ('map-progress','battle-progress','graphics-only'):
        result+='\nОбновлений / Completed updates: '+str(max(0,min(report.completed,MAX_COUNTER)))
    result+='\nНе проверяет сетевое соединение, ходы в бою или причину паузы. / Does not verify network, combat turns or cause of a pause.'
    result+='\nВо время замеров оставь игру свёрнутой либо видимой, в зависимости от проверяемого режима. / Keep the window in the state you want to test during sampling.'
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game',required=True,type=Path)
    parser.add_argument('--seconds',type=int,choices=range(1,6),default=2)
    args=parser.parse_args()
    print(render(observe(args.game,args.seconds)))

if __name__=='__main__':main()
