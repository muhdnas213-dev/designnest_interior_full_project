import os
from django.db import models
from django.contrib.auth.models import User
from decimal import Decimal

# ---------------------------------------------------------
# 1. User Profiles (Role-based: Client & Designer)
# ---------------------------------------------------------
class ClientProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='client_profile')
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Client: {self.user.get_full_name() or self.user.username}"


class DesignerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='designer_profile')
    phone = models.CharField(max_length=20, blank=True)
    bio = models.TextField(blank=True)
    portfolio_url = models.URLField(blank=True)
    experience_years = models.PositiveIntegerField(default=1)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Designer: {self.user.get_full_name() or self.user.username}"


# ---------------------------------------------------------
# 2. Project & Room Management
# ---------------------------------------------------------
class Project(models.Model):
    STATUS_CHOICES = [
        ('planning', 'Planning & Design'),
        ('in_progress', 'In Progress / Procurement'),
        ('completed', 'Completed'),
        ('on_hold', 'On Hold'),
    ]

    client = models.ForeignKey(ClientProfile, on_delete=models.CASCADE, related_name='projects')
    name = models.CharField(max_length=200)
    style = models.CharField(max_length=100, help_text="e.g. Modern Minimalist, Japandi, Scandinavian, Industrial")
    description = models.TextField(blank=True)
    budget = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, help_text="Total estimated budget in INR")
    delivery_pincode = models.CharField(max_length=10, blank=True, help_text="Project site postal pincode")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='planning')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    @property
    def total_rooms_count(self):
        return self.rooms.count()

    @property
    def approved_quotation(self):
        return (
            self.quotations.filter(status='approved')
            .select_related('designer__user')
            .order_by('-updated_at', '-created_at')
            .first()
        )


class Room(models.Model):
    ROOM_TYPE_CHOICES = [
        ('living_room', 'Living Room'),
        ('master_bedroom', 'Master Bedroom'),
        ('bedroom', 'Bedroom'),
        ('kitchen', 'Kitchen'),
        ('bathroom', 'Bathroom'),
        ('dining_room', 'Dining Room'),
        ('home_office', 'Home Office / Study'),
        ('balcony', 'Balcony / Patio'),
        ('other', 'Other'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='rooms')
    name = models.CharField(max_length=150, help_text="e.g. Master Bedroom, Open Kitchen")
    room_type = models.CharField(max_length=30, choices=ROOM_TYPE_CHOICES, default='living_room')
    length = models.DecimalField(max_digits=6, decimal_places=2, default=0.00, help_text="Length in feet")
    width = models.DecimalField(max_digits=6, decimal_places=2, default=0.00, help_text="Width in feet")
    height = models.DecimalField(max_digits=6, decimal_places=2, default=10.00, help_text="Ceiling height in feet")
    dimensions_unit = models.CharField(max_length=10, default='ft')
    requirements = models.TextField(blank=True, help_text="Specific requirements, preferred colors, lighting, storage needs")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.project.name})"

    @property
    def carpet_area(self):
        """Floor area in sq. ft"""
        return self.length * self.width

    @property
    def wall_area(self):
        """Approximate perimeter wall area in sq. ft (2 * (L+W) * H)"""
        return 2 * (self.length + self.width) * self.height


class RoomImage(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='rooms/')
    caption = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Image for {self.room.name} (#{self.id})"


# ---------------------------------------------------------
# 3. Gemini Multimodal Room Analysis & Cost Estimation
# ---------------------------------------------------------
class RoomAnalysis(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='analyses')
    image = models.ForeignKey(RoomImage, on_delete=models.SET_NULL, null=True, blank=True)
    user_prompt = models.TextField(blank=True, help_text="User instructions or query for the design & cost evaluation")

    # Structured AI Insights
    identified_style = models.CharField(max_length=150, blank=True, help_text="Identified interior design style")
    color_palette = models.JSONField(default=list, blank=True, help_text="Color palette suggestions")
    design_summary = models.TextField(blank=True, help_text="Detailed visual and architectural critique")
    
    # Finished Build Visualizer
    built_room_visual_walkthrough = models.TextField(
        blank=True,
        default="",
        help_text="Immersive narrative of how the finished room looks, feels, and functions once constructed"
    )
    photorealistic_render_prompt = models.TextField(
        blank=True,
        default="",
        help_text="Ready-to-use photorealistic 8K architectural render prompt for image visualizers"
    )

    room_needs = models.JSONField(default=list, blank=True, help_text="List of items/actions the room needs")
    materials_cost_breakdown = models.JSONField(
        default=list,
        blank=True,
        help_text="List of required materials with categories, quantities, unit costs, and estimated costs"
    )
    estimated_total_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    raw_response = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Analysis: {self.identified_style or 'General'} - Room: {self.room.name}"


class Design(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='designs')
    room = models.ForeignKey(Room, on_delete=models.SET_NULL, null=True, blank=True, related_name='designs')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    moodboard_image = models.ImageField(upload_to='designs/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


# ---------------------------------------------------------
# 4. Materials Catalogue, Suppliers & Offers
# ---------------------------------------------------------
class Material(models.Model):
    CATEGORY_CHOICES = [
        ('tiles_vitrified', 'Vitrified Tiles'),
        ('tiles_ceramic', 'Ceramic Wall / Floor Tiles'),
        ('tiles_moroccan', 'Moroccan & Designer Accent Tiles'),
        ('tiles_marble', 'Italian & Marble Finish Tiles'),
        ('tiles_wooden', 'Wooden Finish Floor Planks'),
        ('stone_granite', 'Natural Stone & Granite Slabs'),
        ('wall_paint', 'Wall Paint & Textures'),
        ('lighting', 'Architectural Lighting & Fixtures'),
        ('sanitaryware', 'Sanitaryware & Bath Fittings'),
        ('cabinetry', 'Cabinetry & Hardware Finishes'),
    ]

    name = models.CharField(max_length=200)
    category = models.CharField(max_length=40, choices=CATEGORY_CHOICES, default='tiles_vitrified')
    description = models.TextField(blank=True)
    brand = models.CharField(max_length=100, blank=True)
    product_code = models.CharField(max_length=100, unique=True, blank=True, null=True)
    dimensions = models.CharField(max_length=50, blank=True, help_text="e.g. 600x1200 mm, 2x2 ft")
    finish = models.CharField(max_length=50, blank=True, help_text="e.g. Matt, Glossy, Satin, Rustic")
    unit = models.CharField(max_length=20, default='sq.ft', help_text="e.g. sq.ft, piece, box")
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, help_text="Indicative benchmark price")
    image = models.ImageField(upload_to='materials/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.get_category_display()})"


class Supplier(models.Model):
    STORE_TYPE_CHOICES = [
        ('specialist', 'Specialist Tile & Material Studio'),
        ('marketplace', 'General Marketplace / Retailer'),
    ]

    name = models.CharField(max_length=200)
    store_type = models.CharField(max_length=20, choices=STORE_TYPE_CHOICES, default='specialist')
    contact_person = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    website = models.URLField(blank=True)
    city = models.CharField(max_length=100, default='Bengaluru')
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} [{self.get_store_type_display()}]"


class SupplierOffer(models.Model):
    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name='offers')
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name='offers')
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Supplier offer price")
    unit = models.CharField(max_length=20, default='sq.ft')
    moq = models.PositiveIntegerField(default=1, verbose_name="Minimum Order Quantity")
    gst_included = models.BooleanField(default=True, help_text="Whether 18% GST is included in price")
    delivery_charge = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    availability = models.CharField(max_length=50, default="In Stock")
    serviceable_pincodes = models.TextField(blank=True, default="*", help_text="Comma-separated pincodes or * for pan-city")
    product_url = models.URLField(blank=True)
    price_source = models.CharField(max_length=100, default="Direct Supplier Quotation")
    is_active = models.BooleanField(default=True)
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        # Prioritize specialist suppliers first, then lowest price
        ordering = ['supplier__store_type', 'price']

    def __str__(self):
        return f"{self.supplier.name} - ₹{self.price}/{self.unit} for {self.material.name}"


class SupplierPriceHistory(models.Model):
    offer = models.ForeignKey(SupplierOffer, on_delete=models.CASCADE, related_name='price_history')
    old_price = models.DecimalField(max_digits=10, decimal_places=2)
    new_price = models.DecimalField(max_digits=10, decimal_places=2)
    recorded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Price Change: ₹{self.old_price} -> ₹{self.new_price} on {self.recorded_at.strftime('%Y-%m-%d')}"


# ---------------------------------------------------------
# 5. Room Material Selection & Costing
# ---------------------------------------------------------
class RoomMaterialSelection(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='material_selections')
    material = models.ForeignKey(Material, on_delete=models.CASCADE)
    supplier_offer = models.ForeignKey(SupplierOffer, on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1.0, help_text="Base quantity required (e.g. area in sq.ft)")
    unit_price_snapshot = models.DecimalField(max_digits=10, decimal_places=2, help_text="Price locked at time of selection")
    wastage_percent = models.DecimalField(max_digits=5, decimal_places=2, default=10.00, help_text="Wastage buffer % (e.g. 10%)")
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # Calculate adjusted quantity and estimated cost
        # adjusted_quantity = quantity * (1 + wastage_percent / 100)
        # estimated_cost = adjusted_quantity * unit_price_snapshot
        factor = Decimal('1.0') + (Decimal(str(self.wastage_percent)) / Decimal('100.0'))
        adjusted_qty = Decimal(str(self.quantity)) * factor
        self.estimated_cost = adjusted_qty * Decimal(str(self.unit_price_snapshot))
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.material.name} for {self.room.name} (₹{self.estimated_cost})"


# ---------------------------------------------------------
# 6. Quotations, Revisions & Project Collaboration Files
# ---------------------------------------------------------
class Quotation(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('submitted', 'Submitted to Client'),
        ('approved', 'Approved by Client'),
        ('revised', 'Revision Requested'),
        ('rejected', 'Rejected'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='quotations')
    designer = models.ForeignKey(DesignerProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='quotations')
    title = models.CharField(max_length=200, default="Initial Project Estimate")
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Quotation: {self.title} - ₹{self.total_amount} ({self.get_status_display()})"


class QuotationItem(models.Model):
    quotation = models.ForeignKey(Quotation, on_delete=models.CASCADE, related_name='items')
    category = models.CharField(max_length=100, default="Materials")
    description = models.CharField(max_length=250)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1.0)
    unit = models.CharField(max_length=20, default="sq.ft")
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)

    def save(self, *args, **kwargs):
        self.total_price = Decimal(str(self.quantity)) * Decimal(str(self.unit_price))
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.description} - ₹{self.total_price}"


class Revision(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('in_review', 'In Review'),
        ('resolved', 'Resolved / Implemented'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='revisions')
    requested_by = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    details = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Revision: {self.title} ({self.get_status_display()})"


class ProjectFile(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='project_files/')
    file_name = models.CharField(max_length=200)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file_name


class ProjectMessage(models.Model):
    """In-app communication thread unlocked once a client approves a designer quotation."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='project_messages')
    quotation = models.ForeignKey(
        Quotation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='messages',
    )
    body = models.TextField()
    attachment = models.FileField(upload_to='project_messages/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f"Message by {self.sender.username} on {self.project.name}"

    @property
    def attachment_filename(self):
        if not self.attachment:
            return ''
        return os.path.basename(self.attachment.name)
