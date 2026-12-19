import base64
import os
import tempfile

import bpy
import requests
from mathutils import Matrix, Vector

from . import constants


def decode_base64_data(data):
    if data.startswith("data:"):
        _, data = data.split(",", 1)
    return base64.b64decode(data)


def hex_to_rgba(hex_color, alpha=None):
    hex_color = hex_color.lstrip("#")
    if len(hex_color) not in (6, 8):
        raise ValueError("Color must be 6 or 8 hex characters")
    r = int(hex_color[0:2], 16) / 255.0
    g = int(hex_color[2:4], 16) / 255.0
    b = int(hex_color[4:6], 16) / 255.0
    a = int(hex_color[6:8], 16) / 255.0 if len(hex_color) == 8 else 1.0
    if alpha is not None:
        a = alpha
    return (r, g, b, a)


def image_from_png_bytes(png_data, preferred_name=None):
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as file:
        file.write(png_data)
        temp_path = file.name
    try:
        image = bpy.data.images.load(temp_path, check_existing=False)
        image.pack()
        if preferred_name:
            image.name = preferred_name
        return image
    finally:
        os.remove(temp_path)


def load_glb_from_bytes(glb_data):
    collection = bpy.context.collection
    with tempfile.NamedTemporaryFile(suffix=".glb", delete=False) as file:
        file.write(glb_data)
        temp_path = file.name
    try:
        existing_objects = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=temp_path)
        imported_objects = [obj for obj in bpy.data.objects if obj not in existing_objects]
        if len(imported_objects) != 1:
            raise RuntimeError("Expected exactly one imported object, got " + str(len(imported_objects)))
        obj = imported_objects[0]
        for old_collection in list(obj.users_collection):
            old_collection.objects.unlink(obj)
        collection.objects.link(obj)
        return obj
    finally:
        os.remove(temp_path)


def set_material_texture(obj, texture_node_name, new_image):
    count = 0
    for slot in obj.material_slots:
        material = slot.material
        if material is None or not material.use_nodes:
            continue
        for node in material.node_tree.nodes:
            if node.label == texture_node_name and node.type == "TEX_IMAGE":
                node.image = new_image
                count += 1
    return count


def get_user_outfit(user_id=95964):
    response = requests.get(constants.API_DOMAIN + "/users/outfits?ids=" + str(user_id))
    response.raise_for_status()
    return response.json()[str(user_id)]


def load_clothing_images(clothing_ids):
    images = {}
    missing_ids = []
    for clothing_id in clothing_ids:
        image_name = constants.VORTEX_IMAGE_PREFIX + str(clothing_id)
        image = bpy.data.images.get(image_name)
        if image is not None:
            images[clothing_id] = image
        else:
            missing_ids.append(clothing_id)
    if missing_ids:
        response = requests.get(
            constants.API_DOMAIN + "/clothing/images?ids=" + ",".join(map(str, missing_ids))
        )
        response.raise_for_status()
        for key, value in response.json().items():
            clothing_id = int(key)
            image = image_from_png_bytes(
                decode_base64_data(value),
                preferred_name=constants.VORTEX_IMAGE_PREFIX + key,
            )
            images[clothing_id] = image
    return images


def load_accessory_meshes(accessory_ids):
    accessories = {}
    response = requests.get(
        constants.API_DOMAIN + "/meshes?ids=" + ",".join(map(str, accessory_ids))
    )
    response.raise_for_status()
    for key, value in response.json().items():
        mesh_id = int(key)
        accessory_obj = load_glb_from_bytes(decode_base64_data(value["data"]))
        accessory_obj["accessory_id"] = mesh_id
        accessory_obj["accessory_type"] = value["type"]
        accessories[mesh_id] = accessory_obj
    return accessories


def load_template_collection():
    if not os.path.isfile(constants.TEMPLATE_BLEND):
        raise RuntimeError("Template blend file not found: " + constants.TEMPLATE_BLEND)
    existing_collection = bpy.data.collections.get(constants.VORTEX_RIGS_TEMPLATE_COLLECTION_NAME)
    if existing_collection is not None:
        return existing_collection
    with bpy.data.libraries.load(constants.TEMPLATE_BLEND, link=False) as (data_from, data_to):
        if constants.VORTEX_RIGS_TEMPLATE_COLLECTION_NAME not in data_from.collections:
            raise RuntimeError("Collection not found in template")
        data_to.collections = [constants.VORTEX_RIGS_TEMPLATE_COLLECTION_NAME]
    collection = bpy.data.collections.get(constants.VORTEX_RIGS_TEMPLATE_COLLECTION_NAME)
    if collection is None:
        raise RuntimeError("Failed to load template collection")
    return collection


def remove_template_collection(collection):
    objects = list(collection.all_objects)
    meshes = set()
    armatures = set()
    materials = set()
    for obj in objects:
        data = obj.data
        if data is None:
            continue
        if obj.type == "MESH":
            meshes.add(data)
        elif obj.type == "ARMATURE":
            armatures.add(data)
        for material in getattr(data, "materials", ()):
            if material is not None:
                materials.add(material)
    bpy.data.collections.remove(collection, do_unlink=True)
    for obj in objects:
        if obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in meshes:
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for armature in armatures:
        if armature.users == 0:
            bpy.data.armatures.remove(armature)
    for material in materials:
        if material.users == 0:
            bpy.data.materials.remove(material)


def spawn_character(armature_name="VORTEXIAN_RIG_MALE"):
    template_collection = None
    try:
        template_collection = load_template_collection()
        armature = template_collection.objects.get(armature_name)
        if armature is None or armature.type != "ARMATURE":
            raise RuntimeError("Armature not found: " + armature_name)
        target_collection = bpy.context.collection
        if target_collection is None:
            raise RuntimeError("No active collection")

        new_armature = armature.copy()
        new_armature.data = armature.data.copy()
        target_collection.objects.link(new_armature)
        objects_to_clone = []
        for obj in template_collection.all_objects:
            if obj == armature:
                continue
            parent = obj.parent
            while parent is not None:
                if parent == armature:
                    objects_to_clone.append(obj)
                    break
                parent = parent.parent

        object_map = {}
        for obj in objects_to_clone:
            new_obj = obj.copy()
            if obj.data is not None:
                new_obj.data = obj.data.copy()
            if obj.type == "MESH":
                for index, material in enumerate(obj.data.materials):
                    if material is not None:
                        new_obj.data.materials[index] = material.copy()
            target_collection.objects.link(new_obj)
            object_map[obj] = new_obj

        for old_obj, new_obj in object_map.items():
            if old_obj.parent == armature:
                new_obj.parent = new_armature
            elif old_obj.parent in object_map:
                new_obj.parent = object_map[old_obj.parent]
            new_obj.matrix_parent_inverse = old_obj.matrix_parent_inverse.copy()

        for old_obj, new_obj in object_map.items():
            for modifier in new_obj.modifiers:
                if modifier.type == "ARMATURE" and modifier.object == armature:
                    modifier.object = new_armature

        cursor_location = bpy.context.scene.cursor.location.copy()
        new_armature.matrix_world = armature.matrix_world.copy()
        new_armature.location += cursor_location - new_armature.location
        bpy.ops.object.select_all(action="DESELECT")
        new_armature.select_set(True)
        for obj in object_map.values():
            obj.select_set(True)
        bpy.context.view_layer.objects.active = new_armature
        return new_armature
    finally:
        if template_collection is not None and template_collection.name in bpy.data.collections:
            remove_template_collection(template_collection)


def spawn_user(user_id=95964):
    outfit = get_user_outfit(user_id)
    rig_name = "VORTEXIAN_RIG_FEMALE" if outfit["body_type"] == "female" else "VORTEXIAN_RIG_MALE"
    armature = spawn_character(rig_name)
    body = armature.children[0]
    for key, value in outfit.items():
        body[key] = value
    body_parts = ("head", "torso", "larm", "rarm", "lleg", "rleg")
    for part, color in zip(body_parts, outfit["body_colors"]):
        body["color_" + part] = hex_to_rgba(color)
    body["user_id"] = user_id
    armature["user_id"] = user_id
    body.update_tag()

    texture_ids = {
        "shirt_id": "SHIRT_TEXTURE",
        "pant_id": "PANTS_TEXTURE",
        "face_id": "FACE_TEXTURE",
    }
    clothes_to_download = [outfit[key] for key in texture_ids if outfit[key] is not None]
    if clothes_to_download:
        clothing = load_clothing_images(clothes_to_download)
        for outfit_key, material_name in texture_ids.items():
            clothing_id = outfit[outfit_key]
            if clothing_id is not None and clothing.get(clothing_id) is not None:
                set_material_texture(body, material_name, clothing[clothing_id])

    accessory_ids = outfit["accessory_ids"]
    if accessory_ids:
        accessories = load_accessory_meshes(accessory_ids)
        head_accessory_types = {"hat", "hair", "face_accessory"}
        for accessory_id, accessory in accessories.items():
            world_matrix = accessory.matrix_world.copy()
            world_matrix.translation += bpy.context.scene.cursor.location
            accessory.parent = armature
            accessory.parent_type = "BONE"
            accessory.parent_bone = "Head" if accessory["accessory_type"] in head_accessory_types else "Torso"
            accessory.matrix_world = world_matrix
    armature.name = "VORTEX_USER_" + str(user_id)
    return armature, body


def ensure_object_mode():
    active = bpy.context.view_layer.objects.active
    if active is not None and active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def is_avatar_armature(obj):
    if obj is None or obj.type != "ARMATURE":
        return False
    bones = obj.data.bones
    return constants.HEAD_BONE_NAME in bones and constants.TORSO_BONE_NAME in bones


def avatar_armature_of(obj, predicate=is_avatar_armature):
    if predicate(obj):
        return obj
    if obj is not None and predicate(obj.parent):
        return obj.parent
    return None


def find_avatar_armature(context, predicate=is_avatar_armature):
    for obj in (context.view_layer.objects.active, *context.selected_objects):
        armature = avatar_armature_of(obj, predicate)
        if armature is not None:
            return armature
    armatures = sorted(
        (obj for obj in context.scene.objects if predicate(obj)),
        key=lambda obj: (not obj.name.startswith(constants.AVATAR_ARMATURE_PREFIX), obj.name),
    )
    if not armatures:
        raise RuntimeError("No matching avatar armature found in the scene")
    return armatures[0]


def accessory_bone_name(accessory_type):
    accessory_type = str(accessory_type).lower()
    if accessory_type in constants.HEAD_ACCESSORY_TYPES:
        return constants.HEAD_BONE_NAME
    if any(keyword in accessory_type for keyword in constants.TORSO_ACCESSORY_KEYWORDS):
        return constants.TORSO_BONE_NAME
    return constants.HEAD_BONE_NAME


def attach_to_bone(obj, armature, bone_name, avatar_space_matrix):
    if bone_name not in armature.data.bones:
        raise RuntimeError("Bone not found: " + bone_name)
    obj.parent = armature
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    obj.matrix_parent_inverse = Matrix.Identity(4)
    bpy.context.view_layer.update()
    obj.matrix_world = armature.matrix_world @ avatar_space_matrix


def load_catalog_accessory(asset_id):
    ensure_object_mode()
    armature = find_avatar_armature(bpy.context)
    accessory = load_accessory_meshes([asset_id]).get(asset_id)
    if accessory is None:
        raise RuntimeError("Accessory not found: " + str(asset_id))
    bone_name = accessory_bone_name(accessory["accessory_type"])
    attach_to_bone(accessory, armature, bone_name, accessory.matrix_world.copy())
    select_only(accessory)
    return accessory, bone_name


def import_model_file(filepath):
    extension = os.path.splitext(filepath)[1].lower()
    existing_objects = set(bpy.data.objects)
    if extension in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=filepath)
    elif extension == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=filepath)
        else:
            bpy.ops.import_scene.obj(filepath=filepath)
    elif extension == ".fbx":
        bpy.ops.import_scene.fbx(filepath=filepath)
    else:
        raise RuntimeError("Unsupported file type: " + extension)
    return [obj for obj in bpy.data.objects if obj not in existing_objects]


def build_model_root(imported_objects, name):
    discarded = [obj for obj in imported_objects if obj.type in {"CAMERA", "LIGHT"}]
    kept = [obj for obj in imported_objects if obj not in discarded]
    for obj in discarded:
        bpy.data.objects.remove(obj, do_unlink=True)
    meshes = [obj for obj in kept if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError("The file contains no mesh")
    roots = [obj for obj in kept if obj.parent not in kept]
    if len(roots) == 1:
        return roots[0], meshes
    root = bpy.data.objects.new("VORTEX_ACCESSORY_" + name, None)
    bpy.context.collection.objects.link(root)
    for obj in roots:
        obj.parent = root
    return root, meshes


def world_bounds(meshes):
    corners = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    xs, ys, zs = zip(*corners)
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def head_anchor(armature):
    bone = armature.data.bones[constants.HEAD_BONE_NAME]
    to_avatar_space = armature.matrix_world.inverted()
    points = []
    for child in armature.children_recursive:
        if child.type != "MESH":
            continue
        group = child.vertex_groups.get(constants.HEAD_BONE_NAME)
        if group is None:
            continue
        matrix = to_avatar_space @ child.matrix_world
        for vertex in child.data.vertices:
            if any(item.group == group.index and item.weight > 0.5 for item in vertex.groups):
                points.append(matrix @ vertex.co)
    if not points:
        head = Vector(bone.head_local)
        return Vector((head.x, head.y, head.z + bone.length)), bone.length
    xs, ys, zs = zip(*points)
    top = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(zs)))
    return top, max(max(xs) - min(xs), max(ys) - min(ys))


def fit_to_head(root, meshes, armature):
    bpy.context.view_layer.update()
    top, head_width = head_anchor(armature)
    low, high = world_bounds(meshes)
    width = max(high.x - low.x, high.y - low.y, 1e-6)
    ratio = width / head_width
    if not constants.CUSTOM_ACCESSORY_MIN_HEAD_RATIO <= ratio <= constants.CUSTOM_ACCESSORY_MAX_HEAD_RATIO:
        factor = constants.CUSTOM_ACCESSORY_TARGET_HEAD_RATIO * head_width / width
        root.matrix_world = Matrix.Scale(factor, 4) @ root.matrix_world
        bpy.context.view_layer.update()
        low, high = world_bounds(meshes)
    bottom_center = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    return Matrix.Translation(top - bottom_center) @ root.matrix_world


def load_custom_accessory(filepath):
    ensure_object_mode()
    armature = find_avatar_armature(bpy.context)
    imported_objects = import_model_file(filepath)
    name = os.path.splitext(os.path.basename(filepath))[0]
    root, meshes = build_model_root(imported_objects, name)
    avatar_space_matrix = fit_to_head(root, meshes, armature)
    attach_to_bone(root, armature, constants.HEAD_BONE_NAME, avatar_space_matrix)
    root["accessory_type"] = "custom"
    select_only(root)
    return root


def find_body_mesh(armature):
    slot_names = {identifier for identifier, _, _ in constants.TEXTURE_SLOT_ITEMS}
    for child in armature.children:
        if child.type != "MESH":
            continue
        for material_slot in child.material_slots:
            material = material_slot.material
            if material is None or not material.use_nodes:
                continue
            if any(node.label in slot_names for node in material.node_tree.nodes):
                return child
    return None


def has_body_mesh(obj):
    return obj is not None and obj.type == "ARMATURE" and find_body_mesh(obj) is not None


def find_avatar_body(context):
    return find_body_mesh(find_avatar_armature(context, has_body_mesh))


def apply_texture(body, slot_name, image):
    if set_material_texture(body, slot_name, image) == 0:
        raise RuntimeError("No " + slot_name + " node found on " + body.name)


def load_catalog_texture(texture_id, slot_name):
    body = find_avatar_body(bpy.context)
    image = load_clothing_images([texture_id]).get(texture_id)
    if image is None:
        raise RuntimeError("Texture not found: " + str(texture_id))
    apply_texture(body, slot_name, image)
    return body


def load_custom_texture(filepath, slot_name):
    body = find_avatar_body(bpy.context)
    image = bpy.data.images.load(filepath, check_existing=True)
    image.pack()
    apply_texture(body, slot_name, image)
    return body


if __name__ == "__main__":
    print(get_user_outfit(95964))
    print(spawn_user(95964))
