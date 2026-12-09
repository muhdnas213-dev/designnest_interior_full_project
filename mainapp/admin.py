from django.contrib import admin
from .models import (
    ClientProfile, DesignerProfile, Project, Room, RoomImage,
    RoomAnalysis, Design, Material, Supplier, SupplierOffer,
    SupplierPriceHistory, RoomMaterialSelection, Quotation,
    QuotationItem, Revision, ProjectFile, ProjectMessage
)

@admin.register(ClientProfile)
class ClientProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'city', 'created_at')
    search_fields = ('user__username', 'user__email', 'phone', 'city')

@admin.register(DesignerProfile)
class DesignerProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'experience_years', 'is_verified', 'created_at')
    list_filter = ('is_verified',)
    search_fields = ('user__username', 'user__email')

class RoomInline(admin.TabularInline):
    model = Room
    extra = 1

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'client', 'style', 'budget', 'status', 'created_at')
    list_filter = ('status', 'style')
    search_fields = ('name', 'client__user__username', 'style')
    inlines = [RoomInline]

class RoomImageInline(admin.TabularInline):
    model = RoomImage
    extra = 1

class RoomMaterialSelectionInline(admin.TabularInline):
    model = RoomMaterialSelection
    extra = 1

@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ('name', 'project', 'room_type', 'length', 'width', 'height', 'created_at')
    list_filter = ('room_type',)
    search_fields = ('name', 'project__name')
    inlines = [RoomImageInline, RoomMaterialSelectionInline]

@admin.register(RoomImage)
class RoomImageAdmin(admin.ModelAdmin):
    list_display = ('room', 'caption', 'uploaded_at')

@admin.register(RoomAnalysis)
class RoomAnalysisAdmin(admin.ModelAdmin):
    list_display = ('room', 'identified_style', 'estimated_total_cost', 'created_at')
    list_filter = ('identified_style',)
    search_fields = ('room__name', 'identified_style', 'user_prompt')

class SupplierOfferInline(admin.TabularInline):
    model = SupplierOffer
    extra = 1

@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'brand', 'product_code', 'unit_price', 'unit', 'is_active')
    list_filter = ('category', 'is_active', 'brand')
    search_fields = ('name', 'brand', 'product_code', 'description')
    inlines = [SupplierOfferInline]

@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ('name', 'store_type', 'city', 'phone', 'email', 'is_active')
    list_filter = ('store_type', 'is_active', 'city')
    search_fields = ('name', 'contact_person', 'city')

@admin.register(SupplierOffer)
class SupplierOfferAdmin(admin.ModelAdmin):
    list_display = ('material', 'supplier', 'price', 'unit', 'moq', 'gst_included', 'is_active')
    list_filter = ('is_active', 'supplier__store_type')
    search_fields = ('material__name', 'supplier__name')

@admin.register(RoomMaterialSelection)
class RoomMaterialSelectionAdmin(admin.ModelAdmin):
    list_display = ('room', 'material', 'supplier_offer', 'quantity', 'wastage_percent', 'estimated_cost')
    search_fields = ('room__name', 'material__name')

class QuotationItemInline(admin.TabularInline):
    model = QuotationItem
    extra = 1

@admin.register(Quotation)
class QuotationAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'designer', 'total_amount', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('title', 'project__name')
    inlines = [QuotationItemInline]

@admin.register(Revision)
class RevisionAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'requested_by', 'status', 'created_at')
    list_filter = ('status',)

admin.site.register(Design)
admin.site.register(SupplierPriceHistory)
admin.site.register(ProjectFile)


@admin.register(ProjectMessage)
class ProjectMessageAdmin(admin.ModelAdmin):
    list_display = ('project', 'sender', 'quotation', 'created_at')
    search_fields = ('project__name', 'sender__username', 'body')
    list_filter = ('created_at',)
