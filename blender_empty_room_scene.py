import bpy
import math
from math import radians
from mathutils import Vector


def clean_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)


def set_units_metric_mm():
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0  # 1 BU = 1 meter
    scene.unit_settings.length_unit = 'MILLIMETERS'


def ensure_collection(name: str) -> bpy.types.Collection:
    if name in bpy.data.collections:
        col = bpy.data.collections[name]
    else:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def make_principled_material(
    name: str,
    base_color=(1.0, 1.0, 1.0, 1.0),
    roughness: float = 0.5,
    metallic: float = 0.0,
    specular: float = 0.5,
    transmission: float = 0.0,
    ior: float = 1.45,
) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    principled = nt.nodes.new('ShaderNodeBsdfPrincipled')
    principled.location = (-200, 0)
    nt.links.new(principled.outputs['BSDF'], out.inputs['Surface'])
    principled.inputs['Base Color'].default_value = base_color
    principled.inputs['Metallic'].default_value = metallic
    principled.inputs['Roughness'].default_value = roughness
    principled.inputs['Specular'].default_value = specular
    principled.inputs['IOR'].default_value = ior
    principled.inputs['Transmission'].default_value = transmission
    return mat


def create_box(name: str, size_x: float, size_y: float, size_z: float, location=(0.0, 0.0, 0.0)) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (size_x / 2.0, size_y / 2.0, size_z / 2.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def look_at(obj: bpy.types.Object, target: Vector):
    direction = (target - obj.location).normalized()
    quat = direction.to_track_quat('-Z', 'Y')
    obj.rotation_euler = quat.to_euler()


def setup_world_sky(sun_elevation_deg: float = 35.0, sun_rotation_deg: float = 60.0, sky_strength: float = 1.0):
    world = bpy.data.worlds.get('World')
    if world is None:
        world = bpy.data.worlds.new('World')
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links

    for n in list(nodes):
        nodes.remove(n)

    out = nodes.new('ShaderNodeOutputWorld')
    bg = nodes.new('ShaderNodeBackground')
    sky = nodes.new('ShaderNodeTexSky')

    sky.sky_type = 'NISHITA'
    sky.sun_elevation = math.radians(sun_elevation_deg)
    sky.sun_rotation = math.radians(sun_rotation_deg)
    sky.air_density = 1.0
    sky.dust_density = 0.1
    sky.ozone_density = 1.0

    bg.inputs['Strength'].default_value = sky_strength

    sky.location = (-600, 0)
    bg.location = (-300, 0)

    links.new(sky.outputs['Color'], bg.inputs['Color'])
    links.new(bg.outputs['Background'], out.inputs['Surface'])


def setup_cycles_render(samples: int = 256):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.feature_set = 'SUPPORTED'
    scene.cycles.device = 'GPU'
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.samples = samples
    scene.cycles.preview_samples = min(64, samples)
    scene.cycles.max_bounces = 12
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 12
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.use_fast_gi = True
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False

    view_layer = bpy.context.view_layer
    view_layer.cycles.use_denoising = True
    view_layer.cycles.denoiser = 'OPENIMAGEDENOISE'

    scene.view_settings.view_transform = 'Filmic'
    scene.view_settings.look = 'Medium High Contrast'
    scene.view_settings.exposure = 0.0


def build_room_with_left_window(
    room_width_x: float = 6.0,
    room_depth_y: float = 4.0,
    room_height_z: float = 3.0,
    wall_thickness: float = 0.2,
    window_width: float = 1.8,
    window_height: float = 1.2,
    window_sill_height: float = 0.9,
):
    col = ensure_collection('Architecture')

    floor = create_box('Floor', room_width_x, room_depth_y, 0.05, location=(0.0, 0.0, 0.025))
    ceiling = create_box('Ceiling', room_width_x, room_depth_y, 0.05, location=(0.0, 0.0, room_height_z - 0.025))

    left_wall = create_box(
        'Wall_Left', wall_thickness, room_depth_y, room_height_z,
        location=(-(room_width_x / 2.0) + (wall_thickness / 2.0), 0.0, room_height_z / 2.0)
    )
    right_wall = create_box(
        'Wall_Right', wall_thickness, room_depth_y, room_height_z,
        location=((room_width_x / 2.0) - (wall_thickness / 2.0), 0.0, room_height_z / 2.0)
    )
    back_wall = create_box(
        'Wall_Back', room_width_x - (2.0 * wall_thickness), wall_thickness, room_height_z,
        location=(0.0, -(room_depth_y / 2.0) + (wall_thickness / 2.0), room_height_z / 2.0)
    )
    front_wall = create_box(
        'Wall_Front', room_width_x - (2.0 * wall_thickness), wall_thickness, room_height_z,
        location=(0.0, (room_depth_y / 2.0) - (wall_thickness / 2.0), room_height_z / 2.0)
    )

    for obj in [floor, ceiling, left_wall, right_wall, back_wall, front_wall]:
        if obj.name not in col.objects:
            col.objects.link(obj)
        # Move from master collection if necessary
        try:
            bpy.context.scene.collection.objects.unlink(obj)
        except Exception:
            pass

    cutter = create_box(
        'Window_Cutter', wall_thickness * 2.0, window_width, window_height,
        location=(left_wall.location.x, 0.0, window_sill_height + (window_height / 2.0))
    )

    bpy.context.view_layer.objects.active = left_wall
    left_wall.select_set(True)
    cutter.select_set(True)

    bool_mod = left_wall.modifiers.new(name='Cut_Window', type='BOOLEAN')
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.solver = 'EXACT'
    bool_mod.use_self = False
    bool_mod.object = cutter
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)

    bpy.ops.object.select_all(action='DESELECT')
    cutter.select_set(True)
    bpy.ops.object.delete(use_global=False)

    glass = create_box(
        'Window_Glass', 0.01, window_width, window_height,
        location=(left_wall.location.x, 0.0, window_sill_height + (window_height / 2.0))
    )

    for obj in [glass]:
        if obj.name not in col.objects:
            col.objects.link(obj)
        try:
            bpy.context.scene.collection.objects.unlink(obj)
        except Exception:
            pass

    wall_mat = make_principled_material('Wall_OffWhite', base_color=(0.95, 0.95, 0.95, 1.0), roughness=0.6, specular=0.2)
    floor_mat = make_principled_material('Floor_LightWood', base_color=(0.72, 0.67, 0.60, 1.0), roughness=0.5, specular=0.35)
    ceiling_mat = make_principled_material('Ceiling_White', base_color=(0.98, 0.98, 0.98, 1.0), roughness=0.7, specular=0.2)
    glass_mat = make_principled_material('Glass_Clear', base_color=(1.0, 1.0, 1.0, 1.0), roughness=0.02, specular=0.5, transmission=1.0, ior=1.45)

    for w in [left_wall, right_wall, back_wall, front_wall]:
        if w.data.materials:
            w.data.materials[0] = wall_mat
        else:
            w.data.materials.append(wall_mat)

    if floor.data.materials:
        floor.data.materials[0] = floor_mat
    else:
        floor.data.materials.append(floor_mat)

    if ceiling.data.materials:
        ceiling.data.materials[0] = ceiling_mat
    else:
        ceiling.data.materials.append(ceiling_mat)

    if glass.data.materials:
        glass.data.materials[0] = glass_mat
    else:
        glass.data.materials.append(glass_mat)

    # Hide the back wall to allow a clear interior camera view from the back
    back_wall.hide_viewport = True
    back_wall.hide_render = True

    return {
        'floor': floor,
        'ceiling': ceiling,
        'left_wall': left_wall,
        'right_wall': right_wall,
        'back_wall': back_wall,
        'front_wall': front_wall,
        'glass': glass,
    }


def setup_lighting(room_center: Vector, left_wall_x: float):
    sun_data = bpy.data.lights.new(name='Sun', type='SUN')
    sun_data.energy = 2.5
    sun_data.angle = math.radians(1.5)
    sun_obj = bpy.data.objects.new('Sun', sun_data)
    bpy.context.scene.collection.objects.link(sun_obj)

    sun_obj.location = Vector((left_wall_x - 5.0, -4.0, 6.0))
    look_at(sun_obj, room_center)

    area_data = bpy.data.lights.new(name='WindowArea', type='AREA')
    area_data.shape = 'RECTANGLE'
    area_data.size = 1.4
    area_data.size_y = 2.0
    area_data.energy = 4000.0
    area_obj = bpy.data.objects.new('WindowArea', area_data)
    bpy.context.scene.collection.objects.link(area_obj)

    area_obj.location = Vector((left_wall_x - 0.15, 0.0, 1.5))
    area_obj.rotation_euler = (0.0, math.radians(90.0), 0.0)


def setup_camera_ortho_3m(room_depth_y: float, room_height_z: float) -> bpy.types.Object:
    cam_data = bpy.data.cameras.new('Camera')
    cam_obj = bpy.data.objects.new('Camera', cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)

    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = 3.0  # 3000 mm view width (scene units are meters)
    cam_data.clip_start = 0.01
    cam_data.clip_end = 1000.0

    cam_obj.location = Vector((0.0, -(room_depth_y / 2.0) - 1.5, 1.6))
    look_at(cam_obj, Vector((0.0, 0.0, 1.4)))

    scene = bpy.context.scene
    scene.camera = cam_obj
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.pixel_aspect_x = 1
    scene.render.pixel_aspect_y = 1

    return cam_obj


def create_kitchen_anchor(right_wall_x: float):
    empty = bpy.data.objects.new('Kitchen_Anchor', None)
    empty.empty_display_size = 0.3
    empty.empty_display_type = 'PLAIN_AXES'
    bpy.context.scene.collection.objects.link(empty)
    empty.location = Vector((right_wall_x - 0.65, -1.0, 0.0))
    return empty


def main():
    clean_scene()
    set_units_metric_mm()
    setup_cycles_render(samples=256)
    setup_world_sky(sun_elevation_deg=35.0, sun_rotation_deg=60.0, sky_strength=1.0)

    dims = build_room_with_left_window(
        room_width_x=6.0,
        room_depth_y=4.0,
        room_height_z=3.0,
        wall_thickness=0.2,
        window_width=1.8,
        window_height=1.2,
        window_sill_height=0.9,
    )

    setup_lighting(room_center=Vector((0.0, 0.0, 1.5)), left_wall_x=dims['left_wall'].location.x)
    setup_camera_ortho_3m(room_depth_y=4.0, room_height_z=3.0)
    create_kitchen_anchor(right_wall_x=dims['right_wall'].location.x)


if __name__ == '__main__':
    main()