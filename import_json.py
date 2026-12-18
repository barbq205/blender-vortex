import json
import os
import traceback
import zipfile

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

from . import constants


SOURCE_TO_BLENDER = Matrix((
    (1.0, 0.0, 0.0),
    (0.0, 0.0, -1.0),
    (0.0, 1.0, 0.0),
))


def convert_position(value):
    return SOURCE_TO_BLENDER @ Vector((value["x"], value["y"], value["z"]))


def convert_scale(value):
    return Vector((value["x"], value["z"], value["y"]))


def convert_rotation(value):
    source_quat = Quaternion((value["w"], value["x"], value["y"], value["z"]))
    basis = SOURCE_TO_BLENDER.to_4x4().to_quaternion()
    return basis @ source_quat @ basis.inverted()


def get_input(principled, names):
    for name in names:
        if name in principled.inputs:
            return principled.inputs[name]
    return None


def setup_orm_material(material):
    if not material or not material.use_nodes:
        return
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled = nodes.get("Principled BSDF")
    if principled is None:
        principled = next(
            (node for node in nodes if node.type == "BSDF_PRINCIPLED"),
            None,
        )
    if principled is None:
        return

    base_node = None
    orm_node = None
    for node in nodes:
        if node.type != "TEX_IMAGE":
            continue
        label = (node.label or "").lower()
        name = (node.name or "").lower()
        image_name = (node.image.name if node.image else "").lower()
        text = " ".join((label, name, image_name))
        if "orm" in text:
            orm_node = node
        if "base" in text or "albedo" in text or "diffuse" in text:
            base_node = node

    if orm_node is None:
        return
    if hasattr(orm_node, "image") and orm_node.image:
        orm_node.image.colorspace_settings.name = "Non-Color"

    separate = nodes.get("Vortex ORM Separate")
    multiply = nodes.get("Vortex ORM AO Multiply")
    if separate is None:
        separate_type = "ShaderNodeSeparateColor" if hasattr(bpy.types, "ShaderNodeSeparateColor") else "ShaderNodeSeparateRGB"
        separate = nodes.new(separate_type)
        separate.name = "Vortex ORM Separate"
        separate.label = "ORM Separate RGB"
    if multiply is None:
        multiply = nodes.new("ShaderNodeMixRGB")
        multiply.name = "Vortex ORM AO Multiply"
        multiply.label = "Multiply AO"
        multiply.blend_type = "MULTIPLY"
        multiply.inputs[0].default_value = 1.0

    separate_input = separate.inputs.get("Image")
    if separate_input is None:
        separate_input = next(iter(separate.inputs), None)
    if separate_input:
        links.new(orm_node.outputs["Color"], separate_input)
    if base_node:
        links.new(base_node.outputs["Color"], multiply.inputs[1])
    if "R" in separate.outputs:
        red_output = separate.outputs["R"]
        green_output = separate.outputs["G"]
        blue_output = separate.outputs["B"]
    else:
        red_output = separate.outputs["Red"]
        green_output = separate.outputs["Green"]
        blue_output = separate.outputs["Blue"]
    links.new(red_output, multiply.inputs[2])

    base_input = get_input(principled, ("Base Color",))
    roughness_input = get_input(principled, ("Roughness",))
    metallic_input = get_input(principled, ("Metallic",))
    if base_input:
        links.new(multiply.outputs["Color"], base_input)
    if roughness_input:
        links.new(green_output, roughness_input)
    if metallic_input:
        links.new(blue_output, metallic_input)


def get_material(name):
    name = "Vortex" + name
    material = bpy.data.materials.get(name)
    if material:
        setup_orm_material(material)
        return material

    template_path = constants.TEMPLATE_BLEND
    if os.path.isfile(template_path):
        try:
            with bpy.data.libraries.load(template_path, link=False) as (data_from, data_to):
                if name in data_from.materials:
                    data_to.materials = [name]
        except OSError:
            pass
        material = bpy.data.materials.get(name)
        if material:
            setup_orm_material(material)
            return material

    material = bpy.data.materials.new(name=name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    principled = nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1.0)
        principled.inputs["Roughness"].default_value = 0.5
    return material


def set_custom_property(obj, name, value):
    if value is None:
        obj[name] = None
        return
    try:
        obj[name] = value
    except (TypeError, ValueError):
        obj[name] = json.dumps(value)


def add_cube_uv(mesh, dimensions):
    uv_layer = mesh.uv_layers.get("UVMap")
    if uv_layer is None:
        uv_layer = mesh.uv_layers.new(name="UVMap")

    uv_values = []
    sx, sy, sz = dimensions
    for polygon in mesh.polygons:
        normal = polygon.normal
        for loop_index in polygon.loop_indices:
            vertex = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            if abs(normal.x) > 0.5:
                uv = ((vertex.y / sy) + 0.5, (vertex.z / sz) + 0.5)
            elif abs(normal.y) > 0.5:
                uv = ((vertex.x / sx) + 0.5, (vertex.z / sz) + 0.5)
            else:
                uv = ((vertex.x / sx) + 0.5, (vertex.y / sy) + 0.5)
            uv_values.extend(uv)

    uv_layer.data.foreach_set("uv", uv_values)


def create_part(part, collection=None, groups=None):
    name = part.get("name", "Part")
    dimensions = convert_scale(part["scale"])

    mesh = bpy.data.meshes.new(name + " Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vertex in bm.verts:
        vertex.co.x *= dimensions.x
        vertex.co.y *= dimensions.y
        vertex.co.z *= dimensions.z
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    add_cube_uv(mesh, dimensions)

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = convert_position(part["position"])
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = convert_rotation(part["rotation"])

    color = part.get("color")
    rgba = (1.0, 1.0, 1.0, 1.0)
    if color:
        rgba = (
            float(color["r"]),
            float(color["g"]),
            float(color["b"]),
            float(color["a"]),
        )
    obj.color = rgba
    obj["object_color"] = rgba
    ui = obj.id_properties_ui("object_color")
    ui.update(subtype="COLOR", min=0.0, max=1.0)

    material_name = part.get("material")
    if material_name:
        obj.data.materials.append(get_material(material_name))

    if "cast_shadow" in part:
        obj.visible_shadow = bool(part["cast_shadow"])

    group_name = part.get("group")
    if group_name and groups:
        group_obj = groups.get(str(group_name))
        if group_obj:
            world_matrix = obj.matrix_world.copy()
            obj.parent = group_obj
            obj.matrix_world = world_matrix

    custom_properties = (
        "group",
        "anchored",
        "can_collide",
        "spawn_location",
        "baseplate",
        "custom_appearence",
        "custom_appearance",
        "truss",
        "textures",
        "point_light",
        "spot_light",
    )
    for property_name in custom_properties:
        if property_name in part:
            set_custom_property(obj, property_name, part[property_name])
    return obj


def create_sun(lighting, collection=None):
    light = bpy.data.lights.new("Imported Sun", "SUN")
    sun = bpy.data.objects.new("Imported Sun", light)
    collection.objects.link(sun)
    sun_color = lighting.get("sun_color")
    if sun_color:
        light.color = (sun_color["r"], sun_color["g"], sun_color["b"])
    light.energy = lighting.get("sun_illuminance", 0.0) / 1000.0
    light.use_shadow = bool(lighting.get("sun_shadow_maps_enabled", True))
    sun_rotation = lighting.get("sun_rotation")
    if sun_rotation:
        sun.rotation_mode = "QUATERNION"
        sun.rotation_quaternion = convert_rotation(sun_rotation)
    sun["vortex_main_sun"] = True
    return sun


def group_world_transform(group):
    obj = bpy.data.objects.new(str(group.get("name", group.get("id", "Group"))), None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.location = convert_position(
        group.get("position", {"x": 0, "y": 0, "z": 0})
    )
    if "rotation" in group:
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = convert_rotation(group["rotation"])
    if "scale" in group:
        obj.scale = convert_scale(group["scale"])
    return obj


def create_groups(groups, collection):
    result = {}
    pending = list(groups)
    while pending:
        progress = False
        for group in list(pending):
            group_id = str(group.get("id", group.get("name", "")))
            parent_id = group.get("parent")
            if parent_id is not None:
                parent_id = str(parent_id)
                if parent_id not in result:
                    continue
            obj = group_world_transform(group)
            collection.objects.link(obj)
            if parent_id is not None:
                world_matrix = obj.matrix_world.copy()
                obj.parent = result[parent_id]
                obj.matrix_world = world_matrix
            obj.name = str(group.get("name", group_id or "Group"))
            obj["vortex_group_id"] = group_id
            set_custom_property(obj, "group", group)
            if group_id:
                result[group_id] = obj
            result[obj.name] = obj
            pending.remove(group)
            progress = True
        if not progress:
            break
    return result


def read_vortex_json(filepath):
    if not zipfile.is_zipfile(filepath):
        with open(filepath, "r", encoding="utf-8") as file:
            return json.load(file)
    with zipfile.ZipFile(filepath, "r") as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".json")]
        preferred = [name for name in names if os.path.basename(name).lower() in (
            "scene.json", "project.json", "place.json", "data.json"
        )]
        name = preferred[0] if preferred else (names[0] if names else None)
        if name is None:
            raise ValueError("VRTX archive contains no JSON file")
        return json.loads(archive.read(name).decode("utf-8"))


def import_json(filepath):
    data = read_vortex_json(filepath)
    collection_name = "Imported Vortex Project"
    collection = bpy.data.collections.get(collection_name)
    if collection is None:
        collection = bpy.data.collections.new(collection_name)
        bpy.context.scene.collection.children.link(collection)

    groups = create_groups(data.get("groups", []), collection)
    parts = data.get("parts", [])
    for part in parts:
        create_part(part, collection=collection, groups=groups)
    lighting = data.get("lighting")
    if lighting:
        create_sun(lighting, collection)
    return len(parts)


class IMPORT_OT_vortex_json(bpy.types.Operator):
    bl_idname = "import_scene.vortex_json"
    bl_label = "Import Vortex Place"
    bl_description = "Import a Vortex place JSON or VRTX file"
    bl_options = {"REGISTER", "UNDO"}

    filepath: bpy.props.StringProperty(name="File", subtype="FILE_PATH")
    filter_glob: bpy.props.StringProperty(default="*.json;*.vrtx", options={"HIDDEN"})

    def execute(self, context):
        try:
            count = import_json(self.filepath)
        except Exception as error:
            traceback.print_exc()
            self.report({"ERROR"}, "Import failed: " + str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, "Imported " + str(count) + " parts")
        return {"FINISHED"}

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}


def menu_func_import(self, context):
    self.layout.operator(
        IMPORT_OT_vortex_json.bl_idname,
        text="Vortex Place (.json, .vrtx)",
    )




