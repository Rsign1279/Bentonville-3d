"""Bake a linear panoramic environment from the Nishita atmosphere using Cycles."""
import bpy
import math
from pathlib import Path

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=2
scene.cycles.use_denoising=False
scene.render.resolution_x=2048
scene.render.resolution_y=1024
scene.render.resolution_percentage=100
world=scene.world=bpy.data.worlds.new('Ozark afternoon')
world.use_nodes=True
tree=world.node_tree
sky=tree.nodes.new('ShaderNodeTexSky')
sky.sky_type='NISHITA'
sky.sun_disc=False
sky.sun_elevation=math.radians(42)
sky.sun_rotation=math.radians(142)
sky.altitude=390
sky.dust_density=1.6
tree.links.new(sky.outputs[0],tree.nodes['Background'].inputs[0])
camera=bpy.data.cameras.new('Panorama')
camera.type='PANO'
camera.panorama_type='EQUIRECTANGULAR'
scene.camera=bpy.data.objects.new('Environment capture',camera)
scene.collection.objects.link(scene.camera)
scene.camera.rotation_euler=(math.pi/2,0,-math.pi/2)
scene.render.image_settings.file_format='OPEN_EXR'
scene.render.image_settings.color_depth='16'
scene.render.image_settings.exr_codec='ZIP'
scene.render.filepath=str(Path('master/finishes/ozark.exr').resolve())
bpy.ops.render.render(write_still=True)
