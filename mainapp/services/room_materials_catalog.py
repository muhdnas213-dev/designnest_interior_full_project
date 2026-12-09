"""
Curated Room-Type Materials Catalogue & Room-Suitability Helper.
Covers all 9 DesignNest room types without requiring database schema migrations.
"""

from decimal import Decimal
from pathlib import Path
from django.conf import settings
from mainapp.models import Material, Room, Supplier, SupplierOffer


ROOM_MATERIALS_DATA = [
    # --- Living Room, Dining Room & General Flooring / Feature / Lighting ---
    {
        "name": "Statuario Gold Glazed Vitrified Tile",
        "category": "tiles_vitrified",
        "brand": "Kajaria Eternity",
        "product_code": "KJ-STAT-8016",
        "dimensions": "800x1600 mm",
        "finish": "Polished Glossy",
        "unit": "sq.ft",
        "unit_price": Decimal("125.00"),
        "image_filename": "statuario_gold_tile.jpg",
        "description": "Italian white marble veins with subtle gold accents. Zero porosity and stain resistant for living & dining rooms.",
        "room_types": ["living_room", "dining_room", "other"],
        "supplier": ("Kajaria Studio Elite", "specialist", Decimal("120.00"), 50, Decimal("500.00")),
    },
    {
        "name": "Calacatta Viola Marble-Finish Porcelain Slab",
        "category": "tiles_marble",
        "brand": "Simpolo Couture",
        "product_code": "DN-MARB-CALA",
        "dimensions": "1200x2400 mm",
        "finish": "Bookmatched High Gloss",
        "unit": "sq.ft",
        "unit_price": Decimal("195.00"),
        "image_filename": "calacatta_viola_marble.jpg",
        "description": "Large-format bookmatched marble slab ideal for luxury living spaces, dining foyers, and island cladding.",
        "room_types": ["living_room", "dining_room", "master_bedroom"],
        "supplier": ("Nexion Sintered Stone Atelier", "specialist", Decimal("185.00"), 40, Decimal("650.00")),
    },
    {
        "name": "Warm Terracotta Acoustic Fluted Wall Panels",
        "category": "cabinetry",
        "brand": "SoundDesign Pro",
        "product_code": "SD-FLUTE-TC",
        "dimensions": "120x2400 mm",
        "finish": "Natural Matte Wood Veneer",
        "unit": "sq.ft",
        "unit_price": Decimal("180.00"),
        "image_filename": "fluted_terracotta_panel.jpg",
        "description": "Fluted acoustic paneling combining timber warmth with sound dampening for TV walls, headboards, and study rooms.",
        "room_types": ["living_room", "master_bedroom", "home_office", "dining_room"],
        "supplier": ("Hettich & Greenply Modular Hub", "specialist", Decimal("172.00"), 25, Decimal("400.00")),
    },
    {
        "name": "Architectural Magnetic Track Light Rail (3000K)",
        "category": "lighting",
        "brand": "Lumina Pro Systems",
        "product_code": "LUM-MAG-30K",
        "dimensions": "2 Metre Track + 4 Spots",
        "finish": "Matte Powder Coated Charcoal",
        "unit": "piece",
        "unit_price": Decimal("4800.00"),
        "image_filename": "magnetic_track_light.jpg",
        "description": "Low-voltage 48V magnetic architectural lighting rail with warm glare-free spot & flood modules.",
        "room_types": ["living_room", "dining_room", "home_office"],
        "supplier": ("Philips & Lumina Lighting Studio", "specialist", Decimal("4550.00"), 1, Decimal("250.00")),
    },
    {
        "name": "Royal Ivory Velvet Low-VOC Matte Emulsion",
        "category": "wall_paint",
        "brand": "Asian Paints Royale",
        "product_code": "DN-PAINT-IVRY",
        "dimensions": "2-Coat Interior System",
        "finish": "Low-VOC Silk Matte",
        "unit": "sq.ft",
        "unit_price": Decimal("34.00"),
        "image_filename": "ivory_velvet_paint.jpg",
        "description": "Teflon-shield washable matte interior paint in warm ivory tone suitable for all indoor walls & ceilings.",
        "room_types": ["living_room", "master_bedroom", "bedroom", "dining_room", "home_office", "kitchen", "other"],
        "supplier": ("Asian Paints Color World", "specialist", Decimal("32.00"), 150, Decimal("200.00")),
    },

    # --- Bedrooms & Study Flooring / Carpentry / Lighting ---
    {
        "name": "Nordic Oak Natural Wood Plank Tile",
        "category": "tiles_wooden",
        "brand": "Somany Signature",
        "product_code": "SM-OAK-2012",
        "dimensions": "200x1200 mm",
        "finish": "Satin Matte Timber Grain",
        "unit": "sq.ft",
        "unit_price": Decimal("110.00"),
        "image_filename": "nordic_oak_plank.jpg",
        "description": "Hyper-realistic Scandinavian wood-grain vitrified planks, scratch-proof for bedrooms and study offices.",
        "room_types": ["master_bedroom", "bedroom", "home_office", "living_room"],
        "supplier": ("Somany Grande Surfaces", "specialist", Decimal("105.00"), 40, Decimal("450.00")),
    },
    {
        "name": "HDHMR Fluted Wardrobe & Loft Shutter Finish",
        "category": "cabinetry",
        "brand": "Greenply Club HDHMR",
        "product_code": "DN-CAB-WARD",
        "dimensions": "18mm Carcass + 1mm Laminate",
        "finish": "Textured Warm Oak & Linen",
        "unit": "sq.ft",
        "unit_price": Decimal("1450.00"),
        "image_filename": "hdhmr_fluted_wardrobe.jpg",
        "description": "Moisture-resistant high-density wardrobe joinery with soft-close hinges for master and secondary bedrooms.",
        "room_types": ["master_bedroom", "bedroom", "other"],
        "supplier": ("Hettich & Greenply Modular Hub", "specialist", Decimal("1390.00"), 30, Decimal("800.00")),
    },
    {
        "name": "Upholstered Linen Headboard & Wall Trim Kit",
        "category": "cabinetry",
        "brand": "DesignNest Studio Joinery",
        "product_code": "DN-BED-HEAD",
        "dimensions": "Custom Modular Panels",
        "finish": "Oatmeal Textured Linen + Walnut Trim",
        "unit": "sq.ft",
        "unit_price": Decimal("280.00"),
        "image_filename": "linen_headboard_panel.jpg",
        "description": "Cushioned acoustic headboard panelling with walnut border strips tailored for bedrooms.",
        "room_types": ["master_bedroom", "bedroom"],
        "supplier": ("Hettich & Greenply Modular Hub", "specialist", Decimal("265.00"), 20, Decimal("400.00")),
    },
    {
        "name": "Warm 3000K Anti-Glare COB & Bedside Sconce Kit",
        "category": "lighting",
        "brand": "Philips Architectural",
        "product_code": "DN-LGT-COB6",
        "dimensions": "12W Deep Recessed + Sconce",
        "finish": "Brushed Champagne / Warm White",
        "unit": "piece",
        "unit_price": Decimal("950.00"),
        "image_filename": "cob_bedside_sconce.jpg",
        "description": "CRI 90+ warm 3000K recessed COB downlights and sconce fittings for cozy bedroom ambient lighting.",
        "room_types": ["master_bedroom", "bedroom", "living_room", "other"],
        "supplier": ("Philips & Lumina Lighting Studio", "specialist", Decimal("890.00"), 4, Decimal("200.00")),
    },
    {
        "name": "Pastel Clay & Suede Accent Wall Emulsion",
        "category": "wall_paint",
        "brand": "Berger Silk Glamor",
        "product_code": "DN-PAINT-CLAY",
        "dimensions": "2-Coat + Primer",
        "finish": "Velvet Suede Matte",
        "unit": "sq.ft",
        "unit_price": Decimal("44.00"),
        "image_filename": "pastel_clay_paint.jpg",
        "description": "Rich suede-textured muted clay wall finish to highlight bedroom headboards or dining niches.",
        "room_types": ["bedroom", "master_bedroom", "dining_room"],
        "supplier": ("Asian Paints Color World", "specialist", Decimal("41.00"), 80, Decimal("200.00")),
    },

    # --- Kitchen ---
    {
        "name": "Absolute Black Honed Countertop Granite Slab",
        "category": "stone_granite",
        "brand": "Deccan Stone Works",
        "product_code": "DN-STN-BLKG",
        "dimensions": "20mm Thick Cut-to-Size",
        "finish": "Leather / Honed Stain-Resistant",
        "unit": "sq.ft",
        "unit_price": Decimal("340.00"),
        "image_filename": "black_honed_granite.jpg",
        "description": "Heat-resistant and non-porous honed black granite countertop slab ideal for heavy-duty Indian kitchens & vanity tops.",
        "room_types": ["kitchen", "bathroom", "balcony"],
        "supplier": ("Nexion Sintered Stone Atelier", "specialist", Decimal("320.00"), 20, Decimal("600.00")),
    },
    {
        "name": "Fez Cobalt Blue Handmade Moroccan Tile",
        "category": "tiles_moroccan",
        "brand": "Artisan Terra",
        "product_code": "AT-FEZ-2020",
        "dimensions": "200x200 mm",
        "finish": "Handmade Rustic Encaustic",
        "unit": "sq.ft",
        "unit_price": Decimal("145.00"),
        "image_filename": "moroccan_cobalt_tile.jpg",
        "description": "Handcrafted geometric motif tiles ideal for kitchen backsplashes, wet powder rooms, and balcony feature floors.",
        "room_types": ["kitchen", "bathroom", "balcony"],
        "supplier": ("Kajaria Studio Elite", "specialist", Decimal("138.00"), 25, Decimal("350.00")),
    },
    {
        "name": "BWR Marine Ply Modular Kitchen Cabinets & Tandem Hardware",
        "category": "cabinetry",
        "brand": "Hettich & Century BWR",
        "product_code": "DN-KITCH-MOD",
        "dimensions": "Modular Base & Wall Units",
        "finish": "Anti-Scratch Matte Acrylic",
        "unit": "sq.ft",
        "unit_price": Decimal("1580.00"),
        "image_filename": "modular_kitchen_cabinets.jpg",
        "description": "Waterproof boiling-water-resistant kitchen cabinetry with soft-close tandem channels and corner storage.",
        "room_types": ["kitchen"],
        "supplier": ("Hettich & Greenply Modular Hub", "specialist", Decimal("1520.00"), 35, Decimal("900.00")),
    },
    {
        "name": "Anti-Skid Matte Kitchen Vitrified Floor Tile",
        "category": "tiles_vitrified",
        "brand": "Kajaria Duragres",
        "product_code": "DN-KITCH-FLR",
        "dimensions": "600x1200 mm",
        "finish": "R10 Anti-Skid Matte",
        "unit": "sq.ft",
        "unit_price": Decimal("105.00"),
        "image_filename": "antiskid_kitchen_floor_tile.jpg",
        "description": "Oil and slip-resistant matte vitrified tile engineered for busy domestic kitchen floors.",
        "room_types": ["kitchen", "other"],
        "supplier": ("Kajaria Studio Elite", "specialist", Decimal("98.00"), 40, Decimal("450.00")),
    },
    {
        "name": "Under-Cabinet Linear LED Task Profile Light (4000K)",
        "category": "lighting",
        "brand": "Lumina Pro Systems",
        "product_code": "DN-LGT-TASK",
        "dimensions": "1.2 Metre Aluminum Channel",
        "finish": "Anodized Matte Black",
        "unit": "piece",
        "unit_price": Decimal("1250.00"),
        "image_filename": "linear_led_task_light.jpg",
        "description": "Concealed glare-free LED profile strip lighting for kitchen worktops and home-office study desks.",
        "room_types": ["kitchen", "home_office"],
        "supplier": ("Philips & Lumina Lighting Studio", "specialist", Decimal("1180.00"), 2, Decimal("150.00")),
    },

    # --- Bathroom ---
    {
        "name": "Artisan Terracotta Countertop Vessel Basin",
        "category": "sanitaryware",
        "brand": "Jaquar Artize",
        "product_code": "DN-BATH-BASIN",
        "dimensions": "420x420x140 mm",
        "finish": "Matte Earth Terracotta Ceramic",
        "unit": "piece",
        "unit_price": Decimal("8900.00"),
        "image_filename": "terracotta_vessel_basin.jpg",
        "description": "Sculptural countertop washbasin paired with stain-resistant matte ceramic glaze for bathrooms and powder rooms.",
        "room_types": ["bathroom"],
        "supplier": ("Jaquar & Kohler Bath Gallery", "specialist", Decimal("8450.00"), 1, Decimal("300.00")),
    },
    {
        "name": "Matte Black Thermostatic Rain Shower & Concealed Diverter",
        "category": "sanitaryware",
        "brand": "Kohler Modern",
        "product_code": "DN-BATH-SHWR",
        "dimensions": "300mm Rain Head + Handshower",
        "finish": "PVD Matte Charcoal Brass",
        "unit": "piece",
        "unit_price": Decimal("16500.00"),
        "image_filename": "matte_black_rain_shower.jpg",
        "description": "Corrosion-resistant concealed diverter valve, 12-inch overhead rain shower, and single-lever mixer set.",
        "room_types": ["bathroom"],
        "supplier": ("Jaquar & Kohler Bath Gallery", "specialist", Decimal("15800.00"), 1, Decimal("350.00")),
    },
    {
        "name": "Terrazzo Crema Anti-Skid Porcelain Slab",
        "category": "tiles_ceramic",
        "brand": "Nexion Sintered",
        "product_code": "NX-TERRA-6060",
        "dimensions": "600x600 mm",
        "finish": "R11 Wet-Area Honed Matte",
        "unit": "sq.ft",
        "unit_price": Decimal("98.00"),
        "image_filename": "terrazzo_crema_slab.jpg",
        "description": "Slip-safe terrazzo porcelain slab ideal for bathroom wet floors, foyers, utility areas, and covered balconies.",
        "room_types": ["bathroom", "balcony", "other"],
        "supplier": ("Nexion Sintered Stone Atelier", "specialist", Decimal("92.00"), 40, Decimal("450.00")),
    },
    {
        "name": "Backlit LED Vanity Mirror & Wall Wash Sconce",
        "category": "lighting",
        "brand": "Jaquar Lighting",
        "product_code": "DN-LGT-VANITY",
        "dimensions": "600x900 mm Demister",
        "finish": "IP44 Moisture-Safe Frame",
        "unit": "piece",
        "unit_price": Decimal("4200.00"),
        "image_filename": "backlit_led_vanity_mirror.jpg",
        "description": "Moisture-protected IP44 vanity lighting and mirror strip designed for humid bathroom zones.",
        "room_types": ["bathroom"],
        "supplier": ("Jaquar & Kohler Bath Gallery", "specialist", Decimal("3950.00"), 1, Decimal("200.00")),
    },

    # --- Dining Room, Home Office / Study, Balcony / Patio & Other ---
    {
        "name": "Sculptural Brushed Brass Linear Dining Pendant",
        "category": "lighting",
        "brand": "Atelier Lumina",
        "product_code": "DN-DINE-PEND",
        "dimensions": "1200mm Span (Warm 2700K)",
        "finish": "Brushed Champagne Brass",
        "unit": "piece",
        "unit_price": Decimal("11500.00"),
        "image_filename": "brass_linear_dining_pendant.jpg",
        "description": "Statement linear suspension light crafted to anchor dining tables and kitchen breakfast islands.",
        "room_types": ["dining_room"],
        "supplier": ("Philips & Lumina Lighting Studio", "specialist", Decimal("10800.00"), 1, Decimal("300.00")),
    },
    {
        "name": "Crockery Display & Study Desk HDHMR Millwork Finish",
        "category": "cabinetry",
        "brand": "Merino Laminates",
        "product_code": "DN-MILL-DESK",
        "dimensions": "Custom Built-In Unit",
        "finish": "Matte Walnut + Fluted Glass",
        "unit": "sq.ft",
        "unit_price": Decimal("1350.00"),
        "image_filename": "study_crockery_millwork.jpg",
        "description": "Modular cabinetry package suitable for home-office study desks/bookshelves and dining crockery showcases.",
        "room_types": ["home_office", "dining_room", "other"],
        "supplier": ("Hettich & Greenply Modular Hub", "specialist", Decimal("1290.00"), 25, Decimal("700.00")),
    },
    {
        "name": "Exterior Weatherproof WPC Balcony Deck Planks",
        "category": "tiles_wooden",
        "brand": "Everwood Outdoor",
        "product_code": "DN-BALC-DECK",
        "dimensions": "140x2200 mm Interlocking",
        "finish": "UV-Stabilized Teak Grain",
        "unit": "sq.ft",
        "unit_price": Decimal("175.00"),
        "image_filename": "wpc_balcony_deck_planks.jpg",
        "description": "Termite-proof, rainwater-safe Wood-Plastic Composite decking planks engineered for open balconies and patios.",
        "room_types": ["balcony"],
        "supplier": ("Somany Grande Surfaces", "specialist", Decimal("165.00"), 30, Decimal("500.00")),
    },
    {
        "name": "IP65 Waterproof Exterior Wall Wash & Bollard Light",
        "category": "lighting",
        "brand": "Philips Outdoor",
        "product_code": "DN-BALC-LGT",
        "dimensions": "10W Up-Down Wall Sconce",
        "finish": "Weatherproof Anthracite",
        "unit": "piece",
        "unit_price": Decimal("1850.00"),
        "image_filename": "ip65_outdoor_wall_light.jpg",
        "description": "Rain-sealed IP65 architectural outdoor fixture for balconies, patios, and exterior verandah columns.",
        "room_types": ["balcony"],
        "supplier": ("Philips & Lumina Lighting Studio", "specialist", Decimal("1720.00"), 2, Decimal("200.00")),
    },
    {
        "name": "Apex Ultima Exterior Weather-Shield Texture Paint",
        "category": "wall_paint",
        "brand": "Asian Paints",
        "product_code": "DN-PAINT-EXT",
        "dimensions": "Waterproof 2-Coat + Primer",
        "finish": "Anti-Algal Sand Texture",
        "unit": "sq.ft",
        "unit_price": Decimal("42.00"),
        "image_filename": "exterior_texture_paint.jpg",
        "description": "UV and monsoon-resistant exterior wall coating formulated for balconies, terraces, and patio walls.",
        "room_types": ["balcony"],
        "supplier": ("Asian Paints Color World", "specialist", Decimal("39.00"), 100, Decimal("250.00")),
    },
]


CATEGORY_ROOM_FALLBACK = {
    "living_room": {"tiles_vitrified", "tiles_marble", "tiles_wooden", "wall_paint", "lighting", "cabinetry"},
    "master_bedroom": {"tiles_wooden", "tiles_marble", "wall_paint", "lighting", "cabinetry"},
    "bedroom": {"tiles_wooden", "tiles_vitrified", "wall_paint", "lighting", "cabinetry"},
    "kitchen": {"cabinetry", "stone_granite", "tiles_moroccan", "tiles_vitrified", "tiles_ceramic", "lighting", "wall_paint"},
    "bathroom": {"sanitaryware", "tiles_ceramic", "tiles_moroccan", "stone_granite", "lighting"},
    "dining_room": {"tiles_marble", "tiles_vitrified", "lighting", "cabinetry", "wall_paint"},
    "home_office": {"tiles_wooden", "cabinetry", "lighting", "wall_paint"},
    "balcony": {"tiles_ceramic", "tiles_moroccan", "tiles_wooden", "stone_granite", "lighting", "wall_paint"},
    "other": {"tiles_vitrified", "tiles_ceramic", "tiles_marble", "wall_paint", "lighting", "cabinetry"},
}


_CODE_TO_ROOMS = {
    item["product_code"]: set(item["room_types"])
    for item in ROOM_MATERIALS_DATA
}

_ROOM_LABEL_LOWER_TO_KEY = {
    label.lower(): key
    for key, label in Room.ROOM_TYPE_CHOICES
}


def material_matches_room_type(material: Material, room_type: str) -> bool:
    """Return True if a curated or admin-added Material fits the requested Room.room_type."""
    if not room_type:
        return True
    if material.product_code and material.product_code in _CODE_TO_ROOMS:
        return room_type in _CODE_TO_ROOMS[material.product_code]

    desc_lower = (material.description or "").lower()
    if "[rooms:" in desc_lower:
        segment = desc_lower.split("[rooms:", 1)[1].split("]", 1)[0]
        parts = {part.strip() for part in segment.split(",") if part.strip()}
        chosen_keys = {
            _ROOM_LABEL_LOWER_TO_KEY[part]
            for part in parts
            if part in _ROOM_LABEL_LOWER_TO_KEY
        }
        if chosen_keys:
            return room_type in chosen_keys

    allowed_cats = CATEGORY_ROOM_FALLBACK.get(room_type, CATEGORY_ROOM_FALLBACK["other"])
    return material.category in allowed_cats


def get_recommended_materials_for_room_type(room_type: str, base_queryset=None):
    """Filter active materials suitable for the given room_type, preserving deterministic order."""
    qs = base_queryset if base_queryset is not None else Material.objects.filter(is_active=True)
    matched_ids = [
        mat.id
        for mat in qs.prefetch_related("offers__supplier")
        if material_matches_room_type(mat, room_type)
    ]
    if not matched_ids:
        return qs.none()
    return qs.filter(id__in=matched_ids)


def default_quantity_for_room(room: Room, material: Material) -> tuple[Decimal, Decimal]:
    """Compute realistic (quantity, wastage_percent) for adding a material to a specific room."""
    carpet = Decimal(str(room.carpet_area or 0))
    if carpet <= 0:
        carpet = Decimal("150.00")
    wall = Decimal(str(room.wall_area or 0))
    if wall <= 0:
        wall = Decimal("360.00")

    unit_clean = (material.unit or "sq.ft").strip().lower()
    if unit_clean in ("sq.ft", "sqft", "sq ft"):
        if material.category == "wall_paint":
            return round(wall, 2), Decimal("5.00")
        if material.category == "cabinetry":
            if room.room_type in ("kitchen", "master_bedroom", "bedroom"):
                qty = max((carpet * Decimal("0.45")).quantize(Decimal("1")), Decimal("40"))
            else:
                qty = max((carpet * Decimal("0.25")).quantize(Decimal("1")), Decimal("25"))
            return qty, Decimal("8.00")
        if material.category in ("tiles_moroccan", "stone_granite") and room.room_type in ("kitchen", "bathroom"):
            return Decimal("45.00"), Decimal("10.00")
        return round(carpet, 2), Decimal("10.00")

    if material.category == "lighting":
        lower_name = material.name.lower()
        if any(word in lower_name for word in ("track", "chandelier", "pendant", "vanity")):
            return Decimal("1.00"), Decimal("0.00")
        return Decimal("4.00"), Decimal("0.00")

    return Decimal("1.00"), Decimal("0.00")


def seed_all_room_materials() -> dict:
    """
    Idempotently seed/update all curated materials & specialist supplier offers
    covering all 9 Room Type choices without touching User/Client/Designer accounts.
    """
    media_materials_dir = Path(settings.MEDIA_ROOT) / "materials"
    sup_amazon, _ = Supplier.objects.get_or_create(
        name="Amazon Home & Hardware Marketplace",
        defaults={
            "store_type": "marketplace",
            "contact_person": "Marketplace Support",
            "phone": "1800 3000 9009",
            "email": "seller-support@amazon.in",
            "city": "National",
        },
    )

    created_count = 0
    updated_count = 0
    offers_count = 0

    for item in ROOM_MATERIALS_DATA:
        sup_name, sup_type, sup_price, sup_moq, sup_delivery = item["supplier"]
        supplier, _ = Supplier.objects.get_or_create(
            name=sup_name,
            defaults={
                "store_type": sup_type,
                "city": "Bengaluru",
            },
        )

        image_rel = ""
        img_name = item.get("image_filename")
        if img_name and (media_materials_dir / img_name).is_file():
            image_rel = f"materials/{img_name}"

        defaults = {
            "name": item["name"],
            "category": item["category"],
            "brand": item["brand"],
            "dimensions": item["dimensions"],
            "finish": item["finish"],
            "unit": item["unit"],
            "unit_price": item["unit_price"],
            "description": item["description"],
            "is_active": True,
        }

        material, created = Material.objects.get_or_create(
            product_code=item["product_code"],
            defaults={**defaults, **({"image": image_rel} if image_rel else {})},
        )
        if created:
            created_count += 1
        else:
            changed = False
            if not material.image and image_rel:
                material.image = image_rel
                changed = True
            if not material.is_active:
                material.is_active = True
                changed = True
            if changed:
                material.save()
            updated_count += 1

        _, offer_created = SupplierOffer.objects.get_or_create(
            material=material,
            supplier=supplier,
            defaults={
                "price": sup_price,
                "unit": item["unit"],
                "moq": sup_moq,
                "gst_included": True,
                "delivery_charge": sup_delivery,
                "availability": "In Stock",
                "serviceable_pincodes": "*",
                "price_source": f"{sup_name} Direct Catalogue",
                "is_active": True,
            },
        )
        if offer_created:
            offers_count += 1

        # Add marketplace comparison offer on top flagship items if absent
        if item["category"] in ("tiles_vitrified", "tiles_wooden", "lighting", "sanitaryware"):
            _, mp_created = SupplierOffer.objects.get_or_create(
                material=material,
                supplier=sup_amazon,
                defaults={
                    "price": (item["unit_price"] * Decimal("1.08")).quantize(Decimal("0.01")),
                    "unit": item["unit"],
                    "moq": max(sup_moq, 1),
                    "gst_included": True,
                    "delivery_charge": sup_delivery + Decimal("250.00"),
                    "availability": "Marketplace Fulfilled",
                    "serviceable_pincodes": "*",
                    "price_source": "Marketplace Listing",
                    "is_active": True,
                },
            )
            if mp_created:
                offers_count += 1

    return {
        "created": created_count,
        "updated": updated_count,
        "offers": offers_count,
        "total_catalog": Material.objects.filter(is_active=True).count(),
    }
