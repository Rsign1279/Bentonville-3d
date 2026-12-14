"""Render the additional destination cameras from the open city master.

    blender -b master/Bentonville.blend -t 4 --python-exit-code 1 \
        -P scripts/showcase.py -- --width 1280 --samples 6 --resume i49 west
    python scripts/showcase.py --list

Run at the repository root. Omit the keys to render all tours. No blend is saved.
"""
import argparse
import json
from pathlib import Path
import re
import sys

MANIFEST=Path('reports/tours.json')
FOLDER=Path('docs/realism')


def parse(argv):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--width',type=int,default=1280)
    parser.add_argument('--samples',type=int,default=6)
    parser.add_argument('--folder',type=Path,default=FOLDER)
    parser.add_argument('--resume',action='store_true',help='Skip existing JPEGs of the requested dimensions')
    parser.add_argument('--denoise',action='store_true',help='Request native Cycles denoising on builds with OpenImageDenoise')
    parser.add_argument('--list',action='store_true',help='Check and print jobs without importing Blender')
    parser.add_argument('keys',nargs='*',help='e.g. i49 west or tour_i49 tour_west')
    opts=parser.parse_args(argv)
    if not 160<=opts.width<=16384 or opts.samples<1:
        parser.error('Expected a width of 160–16384 and a positive sample count')
    opts.height=round(opts.width*.625)
    rows=json.loads(MANIFEST.read_text())
    sites={item['id'].removeprefix('tour_'):item for item in rows}
    assert len(sites)==len(rows)>0
    keys=[k.removeprefix('tour_').removeprefix('tour-') for k in opts.keys] or list(sites)
    unknown=set(keys)-sites.keys()
    if unknown:parser.error('Unknown destination key(s) '+', '.join(sorted(unknown)))
    if len(keys)!=len(set(keys)):parser.error('Duplicate destination')
    jobs=[]
    for key in keys:
        site=sites[key]
        assert re.fullmatch('[a-z0-9_]+',key)
        assert site['view']=='aerial' and site['id']=='tour_'+key
        assert site['target']!=site['position'] and 10<=site['lens']<=120
        output=(opts.folder/('tour-'+key+'.jpg')).resolve()
        if not output.is_relative_to(Path.cwd().resolve()):
            parser.error('The output folder must be within the project')
        jobs.append((site,output))
    return opts,jobs


def jpg_size(path):
    """Validate a complete JPEG and read its baseline/progressive frame size."""
    if not path.is_file():return None
    data=path.read_bytes()
    if not data.startswith(b'\xff\xd8') or not data.endswith(b'\xff\xd9'):return None
    i=2
    while i+9<len(data) and data[i]==255:
        marker=data[i+1]
        size=int.from_bytes(data[i+2:i+4],'big')
        if size<2 or i+2+size>len(data):return None
        if marker in (192,193,194):
            h=int.from_bytes(data[i+5:i+7],'big')
            w=int.from_bytes(data[i+7:i+9],'big')
            return w,h
        if marker==218:return None
        i+=size+2
    return None


def render(opts,jobs):
    import bpy
    from mathutils import Vector
    scene=bpy.context.scene
    if not bpy.data.filepath or tuple(scene.get('origin',()))!=(391000.,4025000.,350.):
        raise RuntimeError('Open master/Bentonville.blend before running this script')
    scene.render.engine='CYCLES'
    scene.render.resolution_percentage=100
    scene.render.resolution_x=opts.width
    scene.render.resolution_y=opts.height
    scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.quality=94
    scene.render.use_file_extension=True
    scene.render.use_persistent_data=True
    scene.cycles.samples=opts.samples
    native=getattr(bpy.app.build_options,'openimagedenoise',False)
    scene.cycles.use_denoising=bool(native and opts.denoise)
    if opts.denoise and not native:
        print('Native denoiser unavailable. Keeping the city compositor filter.',flush=True)
    opts.folder.mkdir(parents=True,exist_ok=True)
    # Reuse a temporary camera in memory. The source camera atlas is untouched.
    data=bpy.data.cameras.new('Landmark tour')
    data.clip_start=.12
    data.clip_end=25000
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36
    obj=bpy.data.objects.new('Landmark tour',data)
    scene.collection.objects.link(obj)
    scene.camera=obj
    for site,path in jobs:
        if opts.resume and jpg_size(path)==(opts.width,opts.height):
            print('SKIP',path.name,flush=True)
            continue
        print('CAPTURE',site['id'],site['name'],path.name,flush=True)
        obj.location=site['position']
        direction=Vector(site['target'])-obj.location
        obj.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
        data.lens=site['lens']
        scene.render.filepath=str(path)
        result=bpy.ops.render.render(write_still=True)
        if 'FINISHED' not in result or jpg_size(path)!=(opts.width,opts.height):
            raise RuntimeError(f'Render failed verification for {path}')


def main():
    options,jobs=parse(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])
    if options.list:
        for site,out in jobs:
            print(site['id'],site['name'],'->',out.relative_to(Path.cwd()))
    else:
        render(options,jobs)


if __name__=='__main__':
    main()
