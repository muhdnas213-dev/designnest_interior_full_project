from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from mainapp.models import (
    ClientProfile, DesignerProfile, Project, Room, Material,
    Supplier, SupplierOffer, RoomMaterialSelection
)

class Command(BaseCommand):
    help = 'Seeds initial demonstration data for DesignNest'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding DesignNest database..."))

        # 1. Superuser / Admin
        admin_user, created = User.objects.get_or_create(username='admin', defaults={
            'email': 'admin@designnest.local',
            'first_name': 'DesignNest',
            'last_name': 'Administrator',
            'is_staff': True,
            'is_superuser': True
        })
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            self.stdout.write(self.style.SUCCESS("Created superuser: admin / admin123"))

        # 2. Demo Client
        client_user, created = User.objects.get_or_create(username='client', defaults={
            'email': 'ananya.sharma@example.com',
            'first_name': 'Ananya',
            'last_name': 'Sharma'
        })
        if created:
            client_user.set_password('client123')
            client_user.save()
        client_profile, _ = ClientProfile.objects.get_or_create(
            user=client_user,
            defaults={'phone': '+91 98765 43210', 'city': 'Bengaluru', 'address': 'Indiranagar 100ft Road'}
        )

        # 3. Demo Designer
        designer_user, created = User.objects.get_or_create(username='designer', defaults={
            'email': 'rohit.verma@example.com',
            'first_name': 'Rohit',
            'last_name': 'Verma'
        })
        if created:
            designer_user.set_password('designer123')
            designer_user.save()
        designer_profile, _ = DesignerProfile.objects.get_or_create(
            user=designer_user,
            defaults={
                'phone': '+91 98800 11223',
                'bio': 'Senior Interior Architect specializing in Warm Minimalist and Mediterranean homes.',
                'experience_years': 8,
                'is_verified': True
            }
        )

        # 4. Demo Project & Rooms
        project, created = Project.objects.get_or_create(
            client=client_profile,
            name="Sobha Palm Residence",
            defaults={
                'style': 'Warm Minimalist / Japandi',
                'description': '3BHK luxury renovation focusing on natural wood textures, stone finishes, and warm architectural lighting.',
                'budget': Decimal('750000.00'),
                'delivery_pincode': '560066',
                'status': 'planning'
            }
        )

        room1, _ = Room.objects.get_or_create(
            project=project,
            name="Living Room & Foyer",
            defaults={
                'room_type': 'living_room',
                'length': Decimal('18.0'),
                'width': Decimal('14.0'),
                'height': Decimal('10.0'),
                'requirements': 'Needs high-gloss marble finish tiles, accent TV wall with fluted louvers, and warm cove lighting.'
            }
        )

        room2, _ = Room.objects.get_or_create(
            project=project,
            name="Master Bedroom",
            defaults={
                'room_type': 'master_bedroom',
                'length': Decimal('16.0'),
                'width': Decimal('13.0'),
                'height': Decimal('10.0'),
                'requirements': 'Nordic wood plank flooring, matte terracotta feature wall behind bed headboard.'
            }
        )

        # 5. Suppliers (Specialist Tile Studios vs General Marketplaces)
        sup_kajaria, _ = Supplier.objects.get_or_create(
            name="Kajaria Studio Elite",
            defaults={
                'store_type': 'specialist',
                'contact_person': 'Vikram Rathore',
                'phone': '+91 80 4123 4567',
                'email': 'elite.bengaluru@kajariaceramics.com',
                'city': 'Bengaluru'
            }
        )

        sup_somany, _ = Supplier.objects.get_or_create(
            name="Somany Grande Surfaces",
            defaults={
                'store_type': 'specialist',
                'contact_person': 'Priya Nair',
                'phone': '+91 80 2233 4455',
                'email': 'gallery@somanytiles.com',
                'city': 'Bengaluru'
            }
        )

        sup_nexion, _ = Supplier.objects.get_or_create(
            name="Nexion Sintered Stone Atelier",
            defaults={
                'store_type': 'specialist',
                'contact_person': 'Marco Rossi',
                'phone': '+91 80 9988 7766',
                'email': 'atelier@nexionsurfaces.com',
                'city': 'Bengaluru'
            }
        )

        sup_amazon, _ = Supplier.objects.get_or_create(
            name="Amazon Home & Hardware Marketplace",
            defaults={
                'store_type': 'marketplace',
                'contact_person': 'Marketplace Support',
                'phone': '1800 3000 9009',
                'email': 'seller-support@amazon.in',
                'city': 'National'
            }
        )

        # 6. Materials
        materials_data = [
            {
                'name': 'Statuario Gold Glazed Vitrified Tile',
                'category': 'tiles_vitrified',
                'brand': 'Kajaria Eternity',
                'product_code': 'KJ-STAT-8016',
                'dimensions': '800x1600 mm',
                'finish': 'Polished Glossy',
                'unit': 'sq.ft',
                'unit_price': Decimal('125.00'),
                'description': 'Luxurious Italian white marble veins with subtle champagne gold accents. Zero porosity and stain resistant.'
            },
            {
                'name': 'Nordic Oak Natural Wood Plank Tile',
                'category': 'tiles_wooden',
                'brand': 'Somany Signature',
                'product_code': 'SM-OAK-2012',
                'dimensions': '200x1200 mm',
                'finish': 'Satin Matte Texture',
                'unit': 'sq.ft',
                'unit_price': Decimal('110.00'),
                'description': 'Hyper-realistic Scandinavian timber grain with warm honey undertones. Perfect for bedrooms and studies.'
            },
            {
                'name': 'Fez Cobalt Blue Handmade Moroccan Tile',
                'category': 'tiles_moroccan',
                'brand': 'Artisan Terra',
                'product_code': 'AT-FEZ-2020',
                'dimensions': '200x200 mm',
                'finish': 'Handmade Rustic Encaustic',
                'unit': 'sq.ft',
                'unit_price': Decimal('145.00'),
                'description': 'Handcrafted geometric motifs inspired by Moroccan Riads. Ideal for kitchen backsplashes and powder rooms.'
            },
            {
                'name': 'Terrazzo Crema Porcelain Slab',
                'category': 'tiles_ceramic',
                'brand': 'Nexion Sintered',
                'product_code': 'NX-TERRA-6060',
                'dimensions': '600x600 mm',
                'finish': 'Honed Matte',
                'unit': 'sq.ft',
                'unit_price': Decimal('98.00'),
                'description': 'Contemporary Italian terrazzo with micro-quartz chips in warm cream and terracotta tones.'
            },
            {
                'name': 'Warm Terracotta Acoustic Fluted Wall Panels',
                'category': 'cabinetry',
                'brand': 'SoundDesign Pro',
                'product_code': 'SD-FLUTE-TC',
                'dimensions': '120x2400 mm',
                'finish': 'Natural Matte Wood Veneer',
                'unit': 'sq.ft',
                'unit_price': Decimal('180.00'),
                'description': 'Fluted acoustic paneling combining natural timber warmth with acoustic dampening for modern feature walls.'
            },
            {
                'name': 'Architectural Magnetic Track Light Rail (3000K)',
                'category': 'lighting',
                'brand': 'Lumina Pro Systems',
                'product_code': 'LUM-MAG-30K',
                'dimensions': '2 Metre Track + 4 Spotlights',
                'finish': 'Matte Powder Coated Charcoal',
                'unit': 'piece',
                'unit_price': Decimal('4800.00'),
                'description': 'Low-voltage 48V magnetic architectural rail system with glare-free warm spot and flood lighting.'
            },
        ]

        created_materials = []
        for m_data in materials_data:
            mat, _ = Material.objects.get_or_create(
                product_code=m_data['product_code'],
                defaults=m_data
            )
            created_materials.append(mat)

        # 7. Supplier Offers (Demonstrating ranking: specialist stores ordered ahead of marketplaces)
        # Material 1: Statuario Gold
        SupplierOffer.objects.get_or_create(
            material=created_materials[0],
            supplier=sup_kajaria,
            defaults={
                'price': Decimal('120.00'),
                'unit': 'sq.ft',
                'moq': 50,
                'gst_included': True,
                'delivery_charge': Decimal('500.00'),
                'availability': 'Ready in Bangalore Warehouse',
                'serviceable_pincodes': '560001,560066,560038,560102',
                'price_source': 'Direct Kajaria Studio Partner Feed'
            }
        )
        SupplierOffer.objects.get_or_create(
            material=created_materials[0],
            supplier=sup_amazon,
            defaults={
                'price': Decimal('135.00'),
                'unit': 'sq.ft',
                'moq': 100,
                'gst_included': True,
                'delivery_charge': Decimal('1200.00'),
                'availability': 'Third-party Seller',
                'serviceable_pincodes': '*',
                'price_source': 'Marketplace Listing'
            }
        )

        # Material 2: Nordic Oak
        SupplierOffer.objects.get_or_create(
            material=created_materials[1],
            supplier=sup_somany,
            defaults={
                'price': Decimal('108.00'),
                'unit': 'sq.ft',
                'moq': 40,
                'gst_included': True,
                'delivery_charge': Decimal('450.00'),
                'availability': 'In Stock (Whitefield Showroom)',
                'serviceable_pincodes': '560066,560048,560037',
                'price_source': 'Somany Authorized Dealer'
            }
        )

        # 8. Sample Room Material Selection
        RoomMaterialSelection.objects.get_or_create(
            room=room1,
            material=created_materials[0],
            defaults={
                'quantity': Decimal('252.00'),
                'unit_price_snapshot': Decimal('120.00'),
                'wastage_percent': Decimal('10.00'),
                'notes': 'Living room flooring with 10% diagonal cutting wastage'
            }
        )

        self.stdout.write(self.style.SUCCESS("DesignNest database successfully seeded with clients, designers, projects, tiles, suppliers and offers!"))
