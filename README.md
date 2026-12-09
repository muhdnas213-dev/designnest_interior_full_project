# DESIGNNEST
### Interior Design Planning, Gemini AI Multimodal Vision & Materials Management Platform

A modern, production-grade Django web application connecting homeowners and interior designers. Features client/designer workspaces, room hierarchies, tile & materials catalogues with ranked supplier offers, and **Google Gemini Multimodal AI** for room style identification, design needs assessment, and automated Bill of Materials (BOM) cost calculations.

---

## 🌟 Key Features

1. **Multimodal AI Room Analysis & Cost Breakdown (Google Gemini API)**:
   - Upload any room photo along with a **custom user prompt** (e.g., *"What style is this room? What materials and budget do I need for a warm minimalist renovation under ₹60,000?"*).
   - Google Gemini inspects the image and returns:
     - **Identified Design Style** (e.g., *Japandi Warm Minimalist, Contemporary Luxury, Mid-Century Modern*).
     - **Extracted Color Palette** (4–5 complementary tones).
     - **Architectural & Spatial Critique**.
     - **Room Needs Checklist** (lighting, surface updates, storage, joinery).
     - **Itemized Bill of Materials (BOM) Table** (Categories, material names, estimated quantities, realistic unit rates, and total line-item costs).
     - **Total Estimated Materials Budget**.
   - Includes graceful fallback simulation for seamless offline development if an API key is not yet configured.

2. **Role-Based Authentication & Workspaces**:
   - **Client Dashboard**: Manage interior projects, track rooms, view Gemini analyses, and monitor committed budgets.
   - **Designer Studio**: Review client projects, architectural dimensions, and prepare material specifications.

3. **Tile & Materials Catalogue with Supplier Offer Ranking**:
   - Comprehensive catalogue covering Vitrified Tiles, Ceramic, Moroccan Accents, Italian Marble, Wood Planks, and Architectural Lighting.
   - **Specialist Supplier Prioritization**: Sourcing algorithms rank verified specialist tile studios ahead of general marketplaces, followed by lowest price.
   - Full offer tracking: unit prices, MOQs, 18% GST flags, delivery charges, and pincode checks.

4. **Wastage & Material Cost Calculation Engine**:
   - Formulas:
     $$\text{Adjusted Quantity} = \text{Base Quantity} \times \left(1 + \frac{\text{Wastage \%}}{100}\right)$$
     $$\text{Estimated Material Cost} = \text{Adjusted Quantity} \times \text{Unit Price Snapshot}$$

5. **Luxury Aesthetic UI**:
   - Built with Bootstrap 5 and customized with a warm ivory (`#f5f1eb`), terracotta (`#a9684d`), card white (`#fffdf9`), and charcoal (`#302d29`) design system using *Playfair Display* and *DM Sans*.

---

## 🏗️ Project Architecture

```
interior/
│
├── manage.py                   # Django CLI
├── requirements.txt            # Python dependencies
├── .env                        # Local environment configuration
├── .env.example                # Example template
├── README.md                   # Documentation
│
├── Demo/                       # Django project package
│   ├── settings.py             # Settings (MySQL & SQLite support)
│   ├── urls.py                 # Root URL configuration
│   ├── wsgi.py
│   └── asgi.py
│
├── mainapp/                    # Core application
│   ├── models.py               # 13 relational models (Auth, Rooms, AI, Materials, Quotes)
│   ├── views.py                # Views for auth, dashboards, rooms, AI analysis, catalogue
│   ├── urls.py                 # URL routing
│   ├── forms.py                # Validation forms
│   ├── admin.py                # Full Django admin integration
│   │
│   ├── services/
│   │   └── gemini_service.py   # Multimodal Google Gemini API client & fallback engine
│   │
│   ├── management/
│   │   └── commands/
│   │       └── seed_data.py    # Auto-populates demo users, projects, rooms, tiles & suppliers
│   │
│   ├── static/
│   │   └── css/style.css       # Luxury interior design styling
│   │
│   └── templates/mainapp/      # Responsive Bootstrap 5 HTML templates
│       ├── base.html
│       ├── front_page.html
│       ├── login.html
│       ├── signup.html
│       ├── client_dashboard.html
│       ├── designer_dashboard.html
│       ├── create_project.html
│       ├── add_room.html
│       ├── room_details.html
│       ├── single_room_detail.html
│       ├── tile_gallery.html
│       └── tile_detail.html
│
└── media/                      # Uploaded room photographs & materials
```

---

## 🚀 Quick Setup & Run Instructions

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.14)
- (Optional) MySQL 8.0+ if using MySQL; defaults to SQLite for immediate zero-config run.

### 2. Environment Setup
```powershell
# Open terminal in the project directory
cd interior

# Create and activate virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1    # On Windows PowerShell
# source venv/bin/activate     # On Linux / macOS

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Gemini API Key
Open `.env` and insert your Google Gemini API key:
```env
GEMINI_API_KEY=AIzaSy...your_gemini_key_here
```
*(Get a free Gemini API key from https://aistudio.google.com/app/apikey)*

### 4. Database Setup & Migrations
```powershell
# Apply database migrations
python manage.py makemigrations mainapp
python manage.py migrate

# Seed sample data (clients, designers, rooms, tiles, suppliers, offers)
python manage.py seed_data
```

### 5. Run Development Server
```powershell
python manage.py runserver
```
Visit `http://127.0.0.1:8000/` in your browser!

---

## 🔑 Pre-seeded Demo Credentials

After running `python manage.py seed_data`:
* **Client Account:**
  * Username: `client`
  * Password: `client123`
* **Designer Account:**
  * Username: `designer`
  * Password: `designer123`
* **Admin Account:**
  * Username: `admin`
  * Password: `admin123`
  * Admin Portal: `http://127.0.0.1:8000/admin/`

---

## 🗄️ Database Switching (SQLite vs MySQL)

In `.env`:
* **For SQLite (Default, runs anywhere without a database server):**
  ```env
  DB_ENGINE=sqlite
  ```
* **For MySQL (Database name: `Interior`):**
  ```env
  DB_ENGINE=mysql
  DB_NAME=Interior
  DB_USER=root
  DB_PASSWORD=your_mysql_password
  DB_HOST=127.0.0.1
  DB_PORT=3306
  ```

---

## 📄 License & Credits
Developed as part of the **DesignNest** interior design digital workflow architecture. Powered by Google Gemini AI & Django.
