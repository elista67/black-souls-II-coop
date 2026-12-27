"""Read-only structural audit: identify D switches set in explicit victory branches."""
from collections import defaultdict
def fields(obj):
    return obj.fields if hasattr(obj,'fields') else {}
def review_map(map_id,root):
    result={}
    events=fields(root).get(b'@events')
    if not hasattr(events,'pairs'):return result
    for event_id,event in events.pairs:
        if type(event_id) is not int or event_id<=0:continue
        pages=fields(event).get(b'@pages',[])
        conditions=[];resets=[]
        for i,page in enumerate(pages):
            pp=fields(page);c=fields(pp.get(b'@condition'))
            if c.get(b'@self_switch_valid') is True and c.get(b'@self_switch_ch')==b'D':conditions.append(i)
            if any(fields(v).get(b'@code')==123 and fields(v).get(b'@parameters')==[b'D',1] for v in pp.get(b'@list',[])):resets.append(i)
        if not conditions or not set(conditions).intersection(resets):continue
        troops=set()
        for page in pages:
            pp=fields(page)
            if pp.get(b'@trigger')!=2:continue
            cmds=[fields(v) for v in pp.get(b'@list',[])]
            for j,b in enumerate(cmds[:-1]):
                a=b.get(b'@parameters',[]);indent=b.get(b'@indent')
                if b.get(b'@code')!=301 or not (len(a)>=2 and a[0]==0 and type(a[1]) is int and a[1]>0 and type(indent) is int):continue
                if cmds[j+1].get(b'@code')!=601 or cmds[j+1].get(b'@indent')!=indent:continue
                end=next((k for k in range(j+2,len(cmds)) if cmds[k].get(b'@indent',-1)<=indent),len(cmds))
                if any(q.get(b'@code')==123 and q.get(b'@parameters')==[b'D',0] for q in cmds[j+2:end]):
                    troops.add(a[1])
        if troops:result[(map_id,event_id)]=tuple(sorted(troops))
    return result
