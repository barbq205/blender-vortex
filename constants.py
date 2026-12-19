import os

VORTEX_RIGS_TEMPLATE_COLLECTION_NAME = "RIGS"
TEMPLATE_BLEND = os.path.join(os.path.dirname(__file__), "VortexAssets.blend")
API_DOMAIN = "https://playvortex.io/api"
VORTEX_IMAGE_PREFIX = "playvortex_image_"
HEAD_BONE_NAME = "Head"
TORSO_BONE_NAME = "Torso"
AVATAR_ARMATURE_PREFIX = "VORTEX_USER_"
HEAD_ACCESSORY_TYPES = frozenset({"hat", "hair", "face_accessory"})
TORSO_ACCESSORY_KEYWORDS = ("back", "front", "waist", "shoulder")
CUSTOM_ACCESSORY_MIN_HEAD_RATIO = 0.5
CUSTOM_ACCESSORY_MAX_HEAD_RATIO = 2.0
CUSTOM_ACCESSORY_TARGET_HEAD_RATIO = 1.2
TEXTURE_SLOT_ITEMS = (
    ("FACE_TEXTURE", "Face", "Apply to the face texture"),
    ("SHIRT_TEXTURE", "Shirt", "Apply to the shirt texture"),
    ("PANTS_TEXTURE", "Pants", "Apply to the pants texture"),
)
TEXTURE_SLOT_LABELS = {identifier: label for identifier, label, _ in TEXTURE_SLOT_ITEMS}
