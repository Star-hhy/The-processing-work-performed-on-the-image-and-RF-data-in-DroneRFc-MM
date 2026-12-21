"""Export one YOLO detection label per boxed image from a reviewed or initial CSV.
Usage: python export_yolo.py annotations_reviewed.csv --out labels_reviewed
Only consume images listed in the corresponding manifest, not all earlier frames.
"""
from __future__ import annotations
import argparse,csv
from pathlib import Path
HERE=Path(__file__).resolve().parent

def export(table,out):
    classes=['DJI Mavic 3','DJI Mini 2 SE','DJI Mini 3','DJI Air 3','DJI Air 2S']
    with table.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    boxes={}
    for r in rows:
        coords=[r[c] for c in ('x1','y1','x2','y2')]
        if not any(coords):continue
        x1,y1,x2,y2=map(float,coords)
        if not 0<=x1<x2<=2048 or not 0<=y1<y2<=1536:raise ValueError(r['sample_id'])
        tgt=int(r['target_id'])
        if not 0<=tgt<len(classes) or r['target']!=classes[tgt]:raise ValueError(r['target'])
        name=Path(r['rgb_image']).stem
        if not name or name in boxes:raise ValueError(name)
        values=[(x1+x2)/4096,(y1+y2)/3072,(x2-x1)/2048,(y2-y1)/1536]
        boxes[name]=str(tgt)+' '+' '.join(f'{a:.9f}' for a in values)+'\n'
    if out.exists() and any(out.iterdir()):
        raise FileExistsError('Use a new empty output directory for each export: '+str(out))
    out.mkdir(parents=True,exist_ok=True)
    for key,value in boxes.items():
        (out/(key+'.txt')).write_text(value,encoding='ascii')
    (out.parent/'classes.txt').write_text('\n'.join(classes)+'\n',encoding='utf8')
    print(len(boxes),'YOLO files in',out)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('table',type=Path,nargs='?',default=HERE/'annotations.csv')
    p.add_argument('--out',type=Path,default=HERE/'labels')
    args=p.parse_args()
    export(args.table,args.out)
