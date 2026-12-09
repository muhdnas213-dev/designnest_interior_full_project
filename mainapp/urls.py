from django.urls import path
from . import views

urlpatterns = [
    # Public & Authentication
    path('', views.home, name='home'),
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Dashboards
    path('client/dashboard/', views.client_dashboard, name='client_dashboard'),
    path('designer/dashboard/', views.designer_dashboard, name='designer_dashboard'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-dashboard/materials/add/', views.admin_add_material, name='admin_add_material'),
    path('admin-dashboard/materials/<int:material_id>/update-image/', views.admin_update_material_image, name='admin_update_material_image'),
    path('admin-dashboard/materials/<int:material_id>/toggle/', views.admin_toggle_material, name='admin_toggle_material'),
    path('admin-dashboard/suppliers/add/', views.admin_add_supplier_offer, name='admin_add_supplier_offer'),
    path('admin-dashboard/users/<int:user_id>/delete/', views.admin_delete_user, name='admin_delete_user'),

    # Project & Room Workflows
    path('client/estimator/', views.ai_estimator, name='ai_estimator'),
    path('client/project/create/', views.create_project, name='create_project'),
    path('client/project/<int:project_id>/rooms/', views.room_details, name='room_details'),
    path('client/project/<int:project_id>/rooms/add/', views.add_room, name='add_room'),
    path('client/room/<int:room_id>/', views.single_room_detail, name='single_room_detail'),
    path('client/room/<int:room_id>/upload-photo/', views.upload_room_photo, name='upload_room_photo'),

    # Multimodal Gemini Room & Cost Analysis
    path('client/room/<int:room_id>/analyze/', views.analyze_room, name='analyze_room'),

    # Quotations & Approved Project Communication
    path('designer/project/<int:project_id>/quotation/create/', views.create_quotation, name='create_quotation'),
    path('client/quotation/<int:quotation_id>/<str:action>/', views.update_quotation_status, name='update_quotation_status'),
    path('project/<int:project_id>/messages/', views.project_communication, name='project_communication'),
    path('project/<int:project_id>/revisions/add/', views.add_project_revision, name='add_project_revision'),
    path('project/revisions/<int:revision_id>/status/', views.update_revision_status, name='update_revision_status'),

    # Tile & Material Catalogue
    path('materials/tiles/', views.tile_gallery, name='tile_gallery'),
    path('materials/tiles/<int:material_id>/', views.tile_detail, name='tile_detail'),
    path('materials/import/', views.import_materials_excel, name='import_materials_excel'),
    path('materials/import/template/', views.download_materials_excel_template, name='download_materials_excel_template'),
    path('client/room/<int:room_id>/add-material/<int:material_id>/', views.add_material_to_room, name='add_material_to_room'),
]
