import os
from decimal import Decimal
from functools import wraps
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import Exists, OuterRef, Q
from django.views.decorators.http import require_POST

from .models import (
    ClientProfile, DesignerProfile, Project, Room, RoomImage,
    RoomAnalysis, Material, Supplier, SupplierOffer, SupplierPriceHistory,
    RoomMaterialSelection, Quotation, QuotationItem, Revision, ProjectMessage
)
from .forms import (
    UserRegistrationForm, ProjectForm, RoomForm,
    RoomImageUploadForm, RoomAnalysisPromptForm, RoomMaterialSelectionForm,
    MaterialExcelImportForm, MaterialForm, MaterialImageForm, AdminSupplierOfferForm,
    QuotationForm, ProjectMessageForm, RevisionRequestForm
)
from .services.gemini_service import analyze_room_with_gemini
from .services.material_import_service import (
    import_materials_from_excel,
    build_materials_excel_workbook,
)

# ---------------------------------------------------------
# 1. Public Pages & Authentication
# ---------------------------------------------------------
def home(request):
    """Landing page featuring platform highlights and material catalog preview."""
    featured_materials = Material.objects.filter(is_active=True)[:6]
    total_projects = Project.objects.count()
    total_materials = Material.objects.filter(is_active=True).count()
    total_suppliers = Supplier.objects.filter(is_active=True).count()
    
    return render(request, 'mainapp/front_page.html', {
        'featured_materials': featured_materials,
        'stats': {
            'projects': total_projects,
            'materials': total_materials,
            'suppliers': total_suppliers,
        }
    })


def signup_view(request):
    if request.user.is_authenticated:
        return redirect('client_dashboard')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.save()

            role = form.cleaned_data.get('role')
            phone = form.cleaned_data.get('phone', '')

            if role == 'designer':
                DesignerProfile.objects.create(user=user, phone=phone)
                messages.success(request, f"Welcome Designer {user.username}! Your account has been registered.")
                login(request, user)
                return redirect('designer_dashboard')
            else:
                ClientProfile.objects.create(user=user, phone=phone)
                messages.success(request, f"Welcome {user.username}! Your client account has been created.")
                login(request, user)
                return redirect('client_dashboard')
    else:
        form = UserRegistrationForm()

    return render(request, 'mainapp/signup.html', {'form': form})


def _redirect_for_user_role(user):
    if user.is_staff or user.is_superuser:
        return redirect('admin_dashboard')
    if hasattr(user, 'designer_profile'):
        return redirect('designer_dashboard')
    return redirect('client_dashboard')


def client_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if request.user.is_staff or request.user.is_superuser:
            messages.info(request, "Admin accounts manage workspace operations from the Admin Dashboard.")
            return redirect('admin_dashboard')
        if not hasattr(request.user, 'client_profile'):
            messages.error(request, "This page is available to client accounts only.")
            return redirect('designer_dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


def designer_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if request.user.is_staff or request.user.is_superuser:
            messages.info(request, "Admin accounts manage workspace operations from the Admin Dashboard.")
            return redirect('admin_dashboard')
        if not hasattr(request.user, 'designer_profile'):
            messages.error(request, "This page is available to designer accounts only.")
            return redirect('client_dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


def user_can_view_project(user, project):
    if user.is_staff or user.is_superuser:
        return True
    if hasattr(user, 'client_profile'):
        return project.client_id == user.client_profile.id
    if hasattr(user, 'designer_profile'):
        return True
    return False


def _get_approved_quotation(project):
    return project.approved_quotation


def _can_communicate_on_project(user, project):
    """Allow private messages/contact only to project client, approved designer, or admin."""
    approved_quotation = _get_approved_quotation(project)
    if not approved_quotation:
        return False, None
    if user.is_staff or user.is_superuser:
        return True, approved_quotation
    if project.client.user_id == user.id:
        return True, approved_quotation
    if (
        hasattr(user, 'designer_profile')
        and approved_quotation.designer_id == user.designer_profile.id
    ):
        return True, approved_quotation
    return False, approved_quotation


def login_view(request):
    if request.user.is_authenticated:
        return _redirect_for_user_role(request.user)

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            return _redirect_for_user_role(user)
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()

    return render(request, 'mainapp/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out successfully.")
    return redirect('home')


# ---------------------------------------------------------
# 2. Dashboards
# ---------------------------------------------------------
@client_required
def client_dashboard(request):
    client_profile = request.user.client_profile
    projects = (
        client_profile.projects
        .prefetch_related('rooms', 'quotations__designer__user')
        .order_by('-created_at')
    )
    approved_for_project = Quotation.objects.filter(
        project_id=OuterRef('project_id'),
        status='approved',
    )
    quotations = (
        Quotation.objects.filter(project__client=client_profile)
        .annotate(project_has_approved=Exists(approved_for_project))
        .filter(Q(status='approved') | Q(project_has_approved=False))
        .select_related('project', 'designer__user')
        .order_by('-created_at')
    )

    # Recent room analyses across all client projects
    recent_analyses = RoomAnalysis.objects.filter(
        room__project__client=client_profile
    ).select_related('room', 'room__project')[:5]

    return render(request, 'mainapp/client_dashboard.html', {
        'client': client_profile,
        'projects': projects,
        'total_projects': projects.count(),
        'active_projects': projects.filter(status__in=['planning', 'in_progress']).count(),
        'completed_projects': projects.filter(status='completed').count(),
        'quotations': quotations,
        'recent_analyses': recent_analyses,
    })


@designer_required
def designer_dashboard(request):
    designer_profile = request.user.designer_profile
    all_projects = (
        Project.objects
        .select_related('client__user')
        .prefetch_related('quotations__designer__user')
        .order_by('-created_at')
    )
    my_approved_for_project = Quotation.objects.filter(
        project_id=OuterRef('project_id'),
        designer=designer_profile,
        status='approved',
    )
    my_quotations = (
        Quotation.objects.filter(designer=designer_profile)
        .annotate(my_project_approved=Exists(my_approved_for_project))
        .filter(Q(status='approved') | Q(my_project_approved=False))
        .select_related('project', 'project__client__user')
        .order_by('-created_at')
    )
    materials = Material.objects.filter(is_active=True)[:10]

    return render(request, 'mainapp/designer_dashboard.html', {
        'designer': designer_profile,
        'all_projects': all_projects,
        'my_quotations': my_quotations,
        'approved_quotations_count': my_quotations.filter(status='approved').count(),
        'materials': materials,
    })


def _require_admin(request):
    """Return None if user has staff/superuser privileges, otherwise redirect response."""
    if request.user.is_staff or request.user.is_superuser:
        return None
    messages.warning(request, "Admin access required. Sign in with your administrator account (e.g. admin / admin123).")
    return _redirect_for_user_role(request.user)


def _admin_dashboard_context(material_form=None, offer_form=None):
    materials = Material.objects.prefetch_related('offers__supplier').order_by('-created_at', 'id')
    projects = Project.objects.select_related('client__user').prefetch_related('rooms').order_by('-created_at')
    suppliers = Supplier.objects.order_by('store_type', 'name')
    clients = ClientProfile.objects.select_related('user').order_by('-created_at')
    designers = DesignerProfile.objects.select_related('user').order_by('-created_at')

    return {
        'materials': materials,
        'projects': projects,
        'suppliers': suppliers,
        'clients': clients,
        'designers': designers,
        'material_form': material_form or MaterialForm(),
        'offer_form': offer_form or AdminSupplierOfferForm(),
        'stats': {
            'total_projects': projects.count(),
            'active_projects': projects.filter(status__in=['planning', 'in_progress']).count(),
            'total_rooms': Room.objects.count(),
            'total_materials': materials.count(),
            'missing_images': materials.filter(Q(image='') | Q(image__isnull=True)).count(),
            'total_suppliers': suppliers.count(),
            'total_offers': SupplierOffer.objects.filter(is_active=True).count(),
            'total_users': User.objects.count(),
        },
    }


@login_required
def admin_dashboard(request):
    """Custom DesignNest Admin Dashboard using the warm ivory sidebar workspace design."""
    denied = _require_admin(request)
    if denied:
        return denied
    return render(request, 'mainapp/admin_dashboard.html', _admin_dashboard_context())


@login_required
@require_POST
def admin_add_material(request):
    denied = _require_admin(request)
    if denied:
        return denied

    form = MaterialForm(request.POST, request.FILES)
    if form.is_valid():
        material = form.save()
        messages.success(request, f"Material '{material.name}' added to the catalogue!")
        return redirect('admin_dashboard')

    messages.error(request, "Please fix the highlighted errors before saving the material.")
    return render(request, 'mainapp/admin_dashboard.html', _admin_dashboard_context(material_form=form))


@login_required
@require_POST
def admin_update_material_image(request, material_id):
    denied = _require_admin(request)
    if denied:
        return denied

    material = get_object_or_404(Material, id=material_id)
    form = MaterialImageForm(request.POST, request.FILES, instance=material)
    if form.is_valid() and request.FILES.get('image'):
        form.save()
        messages.success(request, f"Updated image for '{material.name}'!")
    else:
        messages.error(request, f"Please choose a valid image file for '{material.name}'.")
    return redirect('admin_dashboard')


@login_required
@require_POST
def admin_toggle_material(request, material_id):
    denied = _require_admin(request)
    if denied:
        return denied

    material = get_object_or_404(Material, id=material_id)
    material.is_active = not material.is_active
    material.save(update_fields=['is_active'])
    state = "visible in" if material.is_active else "hidden from"
    messages.info(request, f"'{material.name}' is now {state} the public gallery.")
    return redirect('admin_dashboard')


@login_required
@require_POST
def admin_add_supplier_offer(request):
    denied = _require_admin(request)
    if denied:
        return denied

    form = AdminSupplierOfferForm(request.POST)
    if form.is_valid():
        offer = form.save(commit=False)
        new_name = (form.cleaned_data.get('new_supplier_name') or '').strip()
        if new_name:
            supplier, _ = Supplier.objects.get_or_create(
                name=new_name,
                defaults={'store_type': form.cleaned_data.get('new_supplier_store_type') or 'specialist'}
            )
            offer.supplier = supplier

        existing = SupplierOffer.objects.filter(material=offer.material, supplier=offer.supplier).first()
        if existing:
            if existing.price != offer.price:
                SupplierPriceHistory.objects.create(offer=existing, old_price=existing.price, new_price=offer.price)
            existing.price = offer.price
            existing.unit = offer.unit
            existing.moq = offer.moq
            existing.gst_included = offer.gst_included
            existing.delivery_charge = offer.delivery_charge
            existing.availability = offer.availability
            existing.serviceable_pincodes = offer.serviceable_pincodes
            existing.is_active = True
            existing.save()
            messages.success(request, f"Updated supplier offer from {offer.supplier.name} for '{offer.material.name}'.")
        else:
            offer.save()
            messages.success(request, f"Added supplier offer from {offer.supplier.name} for '{offer.material.name}'.")
        return redirect('admin_dashboard')

    messages.error(request, "Could not save supplier offer. Check the offer fields.")
    return render(request, 'mainapp/admin_dashboard.html', _admin_dashboard_context(offer_form=form))


@login_required
@require_POST
def admin_delete_user(request, user_id):
    denied = _require_admin(request)
    if denied:
        return denied

    target_user = get_object_or_404(User, id=user_id)
    if target_user.id == request.user.id or target_user.is_superuser or target_user.is_staff:
        messages.error(request, "Administrator accounts cannot be deleted from here.")
        return redirect('admin_dashboard')

    username = target_user.username
    target_user.delete()
    messages.success(request, f"Account '{username}' and its profile data have been deleted.")
    return redirect('admin_dashboard')


# ---------------------------------------------------------
# 3. Project & Room Management
# ---------------------------------------------------------
@login_required
def ai_estimator(request):
    """Open the logged-in user's latest room in the AI Estimator instead of a hardcoded ID."""
    if request.user.is_staff or request.user.is_superuser or hasattr(request.user, 'designer_profile'):
        room = Room.objects.order_by('-id').first()
        if room:
            return redirect('single_room_detail', room_id=room.id)
        messages.info(request, "No client rooms exist yet.")
        return _redirect_for_user_role(request.user)

    client_profile, _ = ClientProfile.objects.get_or_create(user=request.user)
    room = (
        Room.objects.filter(project__client=client_profile, images__isnull=False)
        .order_by('-id')
        .first()
        or Room.objects.filter(project__client=client_profile).order_by('-id').first()
    )
    if room:
        return redirect('single_room_detail', room_id=room.id)

    project = client_profile.projects.order_by('-id').first()
    if project:
        messages.info(request, "Add a room first to run the AI Room Estimator.")
        return redirect('add_room', project_id=project.id)

    messages.info(request, "Create a project and add a room to use the AI Room Estimator.")
    return redirect('create_project')


@login_required
def create_project(request):
    client_profile, _ = ClientProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = ProjectForm(request.POST)
        if form.is_valid():
            project = form.save(commit=False)
            project.client = client_profile
            project.save()
            messages.success(request, f"Project '{project.name}' created successfully!")
            return redirect('room_details', project_id=project.id)
    else:
        form = ProjectForm()

    return render(request, 'mainapp/create_project.html', {'form': form})


def _get_authorized_project(request, project_id):
    if request.user.is_staff or request.user.is_superuser or hasattr(request.user, 'designer_profile'):
        return get_object_or_404(Project, id=project_id)
    client_profile, _ = ClientProfile.objects.get_or_create(user=request.user)
    return get_object_or_404(Project, id=project_id, client=client_profile)


def _can_access_room(user, room):
    return (
        user.is_staff
        or user.is_superuser
        or hasattr(user, 'designer_profile')
        or room.project.client.user == user
    )


@login_required
def room_details(request, project_id):
    """View project details, rooms, quotations, and communication status."""
    project = _get_authorized_project(request, project_id)
    rooms = project.rooms.all().prefetch_related('images', 'analyses', 'material_selections')
    can_communicate, approved_quotation = _can_communicate_on_project(request.user, project)
    quotations = project.quotations.select_related('designer__user').order_by('-created_at')
    if approved_quotation:
        quotations = quotations.filter(id=approved_quotation.id)
    can_edit = (
        request.user.is_staff
        or request.user.is_superuser
        or (hasattr(request.user, 'client_profile') and project.client_id == request.user.client_profile.id)
    )

    return render(request, 'mainapp/room_details.html', {
        'project': project,
        'rooms': rooms,
        'quotations': quotations,
        'approved_quotation': approved_quotation,
        'can_communicate': can_communicate,
        'can_edit': can_edit,
    })


@designer_required
def create_quotation(request, project_id):
    """Allow designers to submit or update a quotation for an unapproved client project."""
    project = get_object_or_404(Project, id=project_id)
    designer_profile = request.user.designer_profile

    approved = project.approved_quotation
    if approved:
        if approved.designer_id == designer_profile.id:
            messages.info(
                request,
                f"Your quotation '{approved.title}' for '{project.name}' is already approved."
            )
            return redirect('project_communication', project_id=project.id)
        messages.warning(request, f"'{project.name}' already has an approved quotation.")
        return redirect('designer_dashboard')

    existing_pending = (
        Quotation.objects.filter(
            project=project,
            designer=designer_profile,
            status__in=['draft', 'submitted', 'revised'],
        )
        .order_by('-created_at')
        .first()
    )

    if request.method == 'POST':
        form = QuotationForm(request.POST, instance=existing_pending)
        if form.is_valid():
            quotation = form.save(commit=False)
            quotation.project = project
            quotation.designer = designer_profile
            quotation.status = 'submitted'
            quotation.save()
            messages.success(
                request,
                'Your quotation has been updated.' if existing_pending else 'Your quotation has been submitted to the client.'
            )
            return redirect('designer_dashboard')
    else:
        form = QuotationForm(instance=existing_pending)

    return render(request, 'mainapp/quotation_form.html', {
        'project': project,
        'form': form,
    })


@login_required
@require_POST
def update_quotation_status(request, quotation_id, action):
    """Approve, reject, or request revision on a submitted quotation."""
    quotation = get_object_or_404(
        Quotation.objects.select_related('project__client__user', 'designer__user'),
        id=quotation_id
    )
    project = quotation.project

    if project.client.user_id != request.user.id and not (request.user.is_staff or request.user.is_superuser):
        messages.error(request, "Only the project owner can respond to quotations.")
        return _redirect_for_user_role(request.user)

    action_clean = (action or '').strip().lower()
    if action_clean == 'approve':
        existing_approved = project.approved_quotation
        if existing_approved and existing_approved.id != quotation.id:
            messages.info(
                request,
                f"Project '{project.name}' already has an approved quotation ('{existing_approved.title}')."
            )
            return redirect('project_communication', project_id=project.id)

        quotation.status = 'approved'
        quotation.save(update_fields=['status', 'updated_at'])
        project.quotations.exclude(id=quotation.id).filter(
            status__in=['draft', 'submitted', 'revised']
        ).update(status='rejected')
        if project.status == 'planning':
            project.status = 'in_progress'
            project.save(update_fields=['status'])
        messages.success(
            request,
            f"Quotation '{quotation.title}' approved! Direct Client-Designer chat and contact details are now unlocked."
        )
        return redirect('project_communication', project_id=project.id)
    elif action_clean == 'reject':
        quotation.status = 'rejected'
        quotation.save(update_fields=['status', 'updated_at'])
        messages.info(request, f"Quotation '{quotation.title}' was declined.")
    elif action_clean == 'revise':
        quotation.status = 'revised'
        quotation.save(update_fields=['status', 'updated_at'])
        messages.info(request, f"Marked '{quotation.title}' for designer revision.")
    else:
        messages.error(request, "Invalid quotation action requested.")

    return redirect('client_dashboard')


def _communication_context(request, project, approved_quotation, message_form=None, revision_form=None):
    designer_profile = approved_quotation.designer
    return {
        'project': project,
        'approved_quotation': approved_quotation,
        'client_profile': project.client,
        'designer_profile': designer_profile,
        'chat_messages': project.messages.select_related('sender').all(),
        'revisions': project.revisions.select_related('requested_by').order_by('-created_at'),
        'message_form': message_form or ProjectMessageForm(),
        'revision_form': revision_form or RevisionRequestForm(),
        'is_client': project.client.user_id == request.user.id,
        'is_designer': bool(
            hasattr(request.user, 'designer_profile')
            and designer_profile
            and designer_profile.id == request.user.designer_profile.id
        ),
        'is_admin': request.user.is_staff or request.user.is_superuser,
    }


@login_required
def project_communication(request, project_id):
    """Unlocked Client <-> Approved Designer workspace: contact card, chat messages, and revisions."""
    project = get_object_or_404(Project.objects.select_related('client__user'), id=project_id)
    allowed, approved_quotation = _can_communicate_on_project(request.user, project)

    if not approved_quotation:
        messages.warning(
            request,
            "Communication and direct contact details unlock once a designer quotation is approved."
        )
        if user_can_view_project(request.user, project):
            return redirect('room_details', project_id=project.id)
        return _redirect_for_user_role(request.user)

    if not allowed:
        messages.error(
            request,
            "Only the project client and the approved designer can access this communication workspace."
        )
        return _redirect_for_user_role(request.user)

    if request.method == 'POST':
        message_form = ProjectMessageForm(request.POST, request.FILES)
        if message_form.is_valid():
            msg = message_form.save(commit=False)
            msg.project = project
            msg.sender = request.user
            msg.quotation = approved_quotation
            msg.save()
            messages.success(request, "Message sent.")
            return redirect('project_communication', project_id=project.id)
        messages.error(request, "Please fix the message or attachment errors below.")
        context = _communication_context(request, project, approved_quotation, message_form=message_form)
        return render(request, 'mainapp/project_communication.html', context)

    context = _communication_context(request, project, approved_quotation)
    return render(request, 'mainapp/project_communication.html', context)


@login_required
@require_POST
def add_project_revision(request, project_id):
    """Post a structured revision request on an approved project."""
    project = get_object_or_404(Project.objects.select_related('client__user'), id=project_id)
    allowed, approved_quotation = _can_communicate_on_project(request.user, project)

    if not allowed:
        messages.error(request, "Revisions can only be submitted on projects with an approved quotation.")
        return _redirect_for_user_role(request.user)

    revision_form = RevisionRequestForm(request.POST)
    if revision_form.is_valid():
        revision = revision_form.save(commit=False)
        revision.project = project
        revision.requested_by = request.user
        revision.status = 'pending'
        revision.save()
        messages.success(request, f"Revision request '{revision.title}' added.")
        return redirect('project_communication', project_id=project.id)

    messages.error(request, "Could not add revision request. Please check the title and details.")
    context = _communication_context(request, project, approved_quotation, revision_form=revision_form)
    return render(request, 'mainapp/project_communication.html', context)


@login_required
@require_POST
def update_revision_status(request, revision_id):
    """Allow the approved designer (or admin) to update revision progress status."""
    revision = get_object_or_404(Revision.objects.select_related('project__client__user'), id=revision_id)
    project = revision.project
    allowed, approved_quotation = _can_communicate_on_project(request.user, project)

    is_approved_designer = bool(
        allowed
        and approved_quotation
        and hasattr(request.user, 'designer_profile')
        and approved_quotation.designer_id == request.user.designer_profile.id
    )
    if not (is_approved_designer or request.user.is_staff or request.user.is_superuser):
        messages.error(request, "Only the approved designer can update revision status.")
        return redirect('project_communication', project_id=project.id)

    new_status = (request.POST.get('status') or '').strip()
    valid_statuses = {choice[0] for choice in Revision.STATUS_CHOICES}
    if new_status in valid_statuses:
        revision.status = new_status
        revision.save(update_fields=['status'])
        messages.success(request, f"Updated '{revision.title}' to {revision.get_status_display()}.")
    else:
        messages.error(request, "Invalid revision status selected.")

    return redirect('project_communication', project_id=project.id)


@login_required
def add_room(request, project_id):
    project = _get_authorized_project(request, project_id)

    if request.method == 'POST':
        form = RoomForm(request.POST, request.FILES)
        if form.is_valid():
            room = form.save(commit=False)
            room.project = project
            room.dimensions_unit = 'ft'
            room.save()
            if 'image' in request.FILES:
                RoomImage.objects.create(room=room, image=request.FILES['image'], caption=f"{room.name} photo")
            messages.success(request, f"Room '{room.name}' added to {project.name}!")
            return redirect('single_room_detail', room_id=room.id)
        else:
            messages.error(request, "Failed to add room. Please verify the fields below.")
    else:
        form = RoomForm()

    return render(request, 'mainapp/add_room.html', {'form': form, 'project': project})


@login_required
def single_room_detail(request, room_id):
    """Detailed view of an individual room, its photos, AI analyses, and selected materials."""
    room = get_object_or_404(Room, id=room_id)
    if not _can_access_room(request.user, room):
        messages.error(request, "Unauthorized access to this project room.")
        return redirect('client_dashboard')

    images = room.images.all().order_by('-uploaded_at')
    analyses = room.analyses.all().order_by('-created_at')
    selections = room.material_selections.select_related('material', 'supplier_offer').all()

    # Calculate total selected materials cost
    total_materials_cost = sum(item.estimated_cost for item in selections)

    image_form = RoomImageUploadForm()
    analysis_form = RoomAnalysisPromptForm()

    project_budget = room.project.budget or Decimal('0.00')
    total_rooms = max(room.project.rooms.count(), 1)
    room_budget = round(project_budget / total_rooms, 2) if project_budget > 0 else Decimal('0.00')
    can_communicate, _ = _can_communicate_on_project(request.user, room.project)

    return render(request, 'mainapp/single_room_detail.html', {
        'room': room,
        'project': room.project,
        'images': images,
        'latest_analysis': analyses.first() if analyses.exists() else None,
        'analyses': analyses,
        'selections': selections,
        'total_materials_cost': total_materials_cost,
        'room_budget': room_budget,
        'total_rooms': total_rooms,
        'can_communicate': can_communicate,
        'image_form': image_form,
        'analysis_form': analysis_form,
    })


@login_required
def upload_room_photo(request, room_id):
    room = get_object_or_404(Room, id=room_id)
    if not _can_access_room(request.user, room):
        messages.error(request, "Permission denied.")
        return redirect('client_dashboard')

    if request.method == 'POST':
        form = RoomImageUploadForm(request.POST, request.FILES)
        if form.is_valid():
            img = form.save(commit=False)
            img.room = room
            img.save()
            messages.success(request, "Room photo uploaded successfully!")
        else:
            messages.error(request, "Failed to upload photo. Please verify image file format.")

    return redirect('single_room_detail', room_id=room.id)


# ---------------------------------------------------------
# 4. Multimodal Gemini Room Analysis & Cost Breakdown
# ---------------------------------------------------------
@login_required
def analyze_room(request, room_id):
    room = get_object_or_404(Room, id=room_id)
    if not _can_access_room(request.user, room):
        messages.error(request, "Permission denied.")
        return redirect('client_dashboard')

    if request.method == 'POST':
        form = RoomAnalysisPromptForm(request.POST)
        user_prompt = ""
        image_id = None
        if form.is_valid():
            user_prompt = form.cleaned_data.get('user_prompt', '')
            image_id = form.cleaned_data.get('image_id')

        # Select target image
        target_image = None
        if image_id:
            target_image = room.images.filter(id=image_id).first()
        if not target_image:
            target_image = room.images.order_by('-uploaded_at').first()

        if not target_image:
            messages.warning(request, "Please upload a room photograph first before triggering AI analysis.")
            return redirect('single_room_detail', room_id=room.id)

        if not os.path.exists(target_image.image.path):
            messages.error(request, "Uploaded room image file is missing on disk. Please upload the photo again.")
            return redirect('single_room_detail', room_id=room.id)

        # Build context with actual dimensions and project budget allocation
        project_budget = float(room.project.budget or 0)
        total_rooms = max(room.project.rooms.count(), 1)
        room_budget = round(project_budget / total_rooms, 2) if project_budget > 0 else 0

        room_context = {
            'name': room.name,
            'type': room.get_room_type_display(),
            'dimensions': f"{room.length}x{room.width} ft (Height: {room.height} ft)",
            'carpet_area': float(room.carpet_area or 0),
            'wall_area': float(room.wall_area or 0),
            'style': room.project.style,
            'project_budget': project_budget,
            'room_budget': room_budget,
            'total_rooms': total_rooms,
            'requirements': room.requirements,
        }

        # Execute Gemini analysis
        result = analyze_room_with_gemini(
            image_path=target_image.image.path,
            user_prompt=user_prompt,
            room_context=room_context
        )

        if result.get("success"):
            data = result.get("data", {})
            total_cost = data.get("total_estimated_cost", 0.0)
            source_label = result.get("source", "Estimator")

            # Save in database
            analysis_record = RoomAnalysis.objects.create(
                room=room,
                image=target_image,
                user_prompt=user_prompt,
                identified_style=data.get("identified_style", "Custom Design"),
                color_palette=data.get("color_palette", []),
                design_summary=data.get("design_summary", ""),
                built_room_visual_walkthrough=data.get("built_room_visual_walkthrough", ""),
                photorealistic_render_prompt=data.get("photorealistic_render_prompt", ""),
                room_needs=data.get("room_needs", []),
                materials_cost_breakdown=data.get("materials", []),
                estimated_total_cost=Decimal(str(total_cost)),
                raw_response=result.get("raw_response", "")
            )
            if result.get("warning"):
                messages.warning(
                    request,
                    f"Used {source_label} because Gemini API returned: {result['warning']}"
                )
            if room_budget > 0:
                messages.success(
                    request,
                    f"AI Analysis complete ({source_label})! Style: '{analysis_record.identified_style}' — "
                    f"Estimate ₹{analysis_record.estimated_total_cost:,.0f} (Target room budget: ₹{room_budget:,.0f})."
                )
            else:
                messages.success(
                    request,
                    f"AI Analysis complete ({source_label})! Style identified: '{analysis_record.identified_style}'"
                )
        else:
            messages.error(request, "AI analysis encountered an issue. Please try again.")

    return redirect('single_room_detail', room_id=room.id)


# ---------------------------------------------------------
# 5. Tile & Material Catalogue & Supplier Comparison
# ---------------------------------------------------------
def tile_gallery(request):
    """Search and browse tiles and interior materials."""
    query = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()

    materials = Material.objects.filter(is_active=True)

    if query:
        materials = materials.filter(
            Q(name__icontains=query) |
            Q(brand__icontains=query) |
            Q(description__icontains=query) |
            Q(product_code__icontains=query)
        )

    if category:
        materials = materials.filter(category=category)

    # Categories list for filter pills
    categories = Material.CATEGORY_CHOICES

    return render(request, 'mainapp/tile_gallery.html', {
        'materials': materials,
        'query': query,
        'search_query': query,
        'selected_category': category,
        'categories': categories,
    })


@login_required
def import_materials_excel(request):
    """Upload an Excel (.xlsx) workbook to bulk-import or update materials, images, and supplier offers."""
    summary = None
    if request.method == 'POST':
        form = MaterialExcelImportForm(request.POST, request.FILES)
        if form.is_valid():
            excel_file = form.cleaned_data['excel_file']
            images_zip = form.cleaned_data.get('images_zip')
            try:
                summary = import_materials_from_excel(excel_file, images_zip_file=images_zip)
                messages.success(
                    request,
                    f"Excel processed: {summary['created']} created, {summary['updated']} updated, "
                    f"{summary['images_attached']} images attached, {summary['offers_saved']} offers saved."
                )
            except Exception as exc:
                messages.error(request, f"Import failed: {exc}")
    else:
        form = MaterialExcelImportForm()

    return render(request, 'mainapp/import_materials.html', {
        'form': form,
        'summary': summary,
        'total_materials': Material.objects.filter(is_active=True).count(),
        'missing_images': Material.objects.filter(is_active=True).filter(Q(image='') | Q(image__isnull=True)).count(),
    })


@login_required
def download_materials_excel_template(request):
    """Download an .xlsx workbook pre-populated with current materials and valid category keys."""
    try:
        workbook_io = build_materials_excel_workbook()
    except ImportError as exc:
        messages.error(request, str(exc))
        return redirect('import_materials_excel')

    response = HttpResponse(
        workbook_io.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="designnest_materials_template.xlsx"'
    return response


def tile_detail(request, material_id):
    """
    Product detail page displaying specifications and supplier offers.
    Prioritizes specialist tile stores first, then sorts by price.
    """
    material = get_object_or_404(Material, id=material_id, is_active=True)

    # Retrieve active supplier offers: specialist stores first, then lowest price
    offers = material.offers.filter(is_active=True).select_related('supplier').order_by(
        'supplier__store_type',
        'price'
    )

    # User rooms for 'Add to Room' quick action
    user_rooms = []
    if request.user.is_authenticated and hasattr(request.user, 'client_profile'):
        user_rooms = Room.objects.filter(project__client=request.user.client_profile)

    selection_form = RoomMaterialSelectionForm()

    return render(request, 'mainapp/tile_detail.html', {
        'material': material,
        'offers': offers,
        'user_rooms': user_rooms,
        'selection_form': selection_form,
    })


@login_required
def add_material_to_room(request, room_id, material_id):
    room = get_object_or_404(Room, id=room_id)
    material = get_object_or_404(Material, id=material_id)

    if request.method == 'POST':
        offer_id = request.POST.get('offer_id')
        supplier_offer = SupplierOffer.objects.filter(id=offer_id).first() if offer_id else None

        # Determine price snapshot
        if supplier_offer:
            unit_price = supplier_offer.price
        else:
            unit_price = material.unit_price

        form = RoomMaterialSelectionForm(request.POST)
        if form.is_valid():
            selection = form.save(commit=False)
            selection.room = room
            selection.material = material
            selection.supplier_offer = supplier_offer
            selection.unit_price_snapshot = unit_price
            selection.save()
            messages.success(request, f"Added '{material.name}' to {room.name} with calculated cost ₹{selection.estimated_cost}!")
            return redirect('single_room_detail', room_id=room.id)
        else:
            messages.error(request, "Failed to add material. Check quantity inputs.")

    return redirect('tile_detail', material_id=material.id)