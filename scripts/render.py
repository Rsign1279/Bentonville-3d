"""Render named inspection cameras from the master, in a separate Blender process."""
import argparse
import sys
from pathlib import Path

import bpy

parser=argparse.ArgumentParser()
parser.add_argument('--width',type=int,default=1024)
parser.add_argument('--samples',type=int,default=6)
parser.add_argument('--folder',type=Path,default=Path('gallery'))
parser.add_argument('--denoise',action='store_true')
parser.add_argument('--resume',action='store_true')
parser.add_argument('cameras',nargs='*')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
scene=bpy.context.scene
scene.render.resolution_x=args.width
scene.render.resolution_y=round(args.width*.625)
scene.cycles.samples=args.samples
scene.cycles.use_denoising=args.denoise
scene.render.use_persistent_data=True
args.folder.mkdir(exist_ok=True,parents=True)
keys=args.cameras or sorted(o.name for o in scene.objects if o.type=='CAMERA')
for key in keys:
    obj=scene.objects[key]
    assert obj.type=='CAMERA'
    path=(args.folder/(key+'.jpg')).resolve()
    if args.resume and path.exists():
        continue
    print('CAPTURE',key,flush=True)
    scene.camera=obj
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    assert path.is_file() and path.stat().st_size>10000
