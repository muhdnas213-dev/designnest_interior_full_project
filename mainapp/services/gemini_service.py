"""
Gemini Multimodal Room Analysis & Material Cost Estimation Service.
Uses Google Gemini API via the google-genai Interactions API and aligns
design scope cleanly with the project/room target budget.
"""

import base64
import json
import logging
import os
import re

logger = logging.getLogger(__name__)

GEMINI_MODELS = ("gemini-4-hydrogen", "gemini-4-argon", "gemini-3.5-flash-lite")

RESPONSE_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "identified_style": {"type": "string"},
        "color_palette": {
            "type": "array",
            "items": {"type": "string"},
        },
        "design_summary": {"type": "string"},
        "built_room_visual_walkthrough": {"type": "string"},
        "photorealistic_render_prompt": {"type": "string"},
        "room_needs": {
            "type": "array",
            "items": {"type": "string"},
        },
        "materials": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "category": {"type": "string"},
                    "material_name": {"type": "string"},
                    "quantity": {"type": "string"},
                    "unit_cost": {"type": "number"},
                    "estimated_cost": {"type": "number"},
                },
                "required": ["category", "material_name", "quantity", "unit_cost", "estimated_cost"],
            },
        },
        "total_estimated_cost": {"type": "number"},
    },
    "required": [
        "identified_style",
        "color_palette",
        "design_summary",
        "built_room_visual_walkthrough",
        "photorealistic_render_prompt",
        "room_needs",
        "materials",
        "total_estimated_cost",
    ],
}


def _parse_numeric_qty(qty_text: str) -> float:
    match = re.search(r"(\d+(?:\.\d+)?)", str(qty_text or ""))
    if not match:
        return 0.0
    val = float(match.group(1))
    return val if val > 0 else 0.0


def _clean_style_label(style_text: str) -> str:
    text = (style_text or "").strip()
    if not text:
        return "Warm Luxury Contemporary"
    return text.title() if text.islower() else text


def _enforce_budget_limit(data: dict, target_budget: float, project_budget: float = 0.0) -> dict:
    """
    Ensures BOM line items match total_estimated_cost and stay within target_budget
    while preserving core items whenever possible.
    """
    materials = list(data.get("materials") or [])
    cleaned = []
    for item in materials:
        est = max(0.0, float(item.get("estimated_cost") or 0))
        unit = max(0.0, float(item.get("unit_cost") or 0))
        qty_str = str(item.get("quantity") or "1 unit")
        qty_num = _parse_numeric_qty(qty_str)
        if est == 0 and unit > 0 and qty_num > 0:
            est = round(unit * qty_num, 2)
        cleaned.append({
            "category": str(item.get("category") or "Material"),
            "material_name": str(item.get("material_name") or "Standard Finish"),
            "quantity": qty_str,
            "unit_cost": round(unit, 2),
            "estimated_cost": round(est, 2),
        })

    data["identified_style"] = _clean_style_label(data.get("identified_style", ""))

    if target_budget and target_budget > 0 and cleaned:
        total = sum(m["estimated_cost"] for m in cleaned)
        deferred = []

        # If far above budget (> 25% over), defer optional tail items first while keeping >= 3 core items
        while total > target_budget * 1.25 and len(cleaned) > 3:
            removed = cleaned.pop()
            deferred.append(removed["category"])
            total = sum(m["estimated_cost"] for m in cleaned)

        # Proportionally scale rates/scope to fit cleanly inside target_budget
        if total > target_budget and total > 0:
            ratio = (target_budget * 0.95) / total
            for m in cleaned:
                new_est = max(250, int(round(m["estimated_cost"] * ratio)))
                m["estimated_cost"] = new_est
                qty_num = _parse_numeric_qty(m["quantity"])
                if qty_num > 0:
                    m["unit_cost"] = round(new_est / qty_num, 2)
                else:
                    m["unit_cost"] = round(m["unit_cost"] * ratio, 2)

            total = sum(m["estimated_cost"] for m in cleaned)
            if total > target_budget and cleaned:
                excess = int(round(total - target_budget))
                largest = max(cleaned, key=lambda x: x["estimated_cost"])
                largest["estimated_cost"] = max(0, int(round(largest["estimated_cost"] - excess)))
                qty_num = _parse_numeric_qty(largest["quantity"])
                if qty_num > 0:
                    largest["unit_cost"] = round(largest["estimated_cost"] / qty_num, 2)

        if deferred or total > 0:
            budget_note = f" Scoped within ₹{target_budget:,.0f} room budget"
            if project_budget > target_budget:
                budget_note += f" (of ₹{project_budget:,.0f} total project)"
            if deferred:
                budget_note += f"; deferred optional items: {', '.join(reversed(deferred))}"
            budget_note += "."
            summary_text = (data.get("design_summary") or "").rstrip()
            if "Scoped within" not in summary_text:
                data["design_summary"] = summary_text + budget_note

    data["materials"] = cleaned
    data["total_estimated_cost"] = round(sum(m["estimated_cost"] for m in cleaned), 2)
    return data


def _extract_json_payload(raw_text: str) -> dict:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _with_meta(data: dict, source: str, warning: str = "") -> str:
    payload = dict(data)
    payload["_meta"] = {
        "source": source,
        "warning": warning,
    }
    return json.dumps(payload)


def analyze_room_with_gemini(image_path: str, user_prompt: str = "", room_context: dict = None) -> dict:
    """
    Sends room image, user prompt, room dimensions, and target budget to Google Gemini API.
    Returns structured analysis containing:
      - identified_style (str)
      - color_palette (list of str)
      - design_summary (str)
      - built_room_visual_walkthrough (str)
      - photorealistic_render_prompt (str)
      - room_needs (list of str)
      - materials (list of dicts with category, material_name, quantity, unit_cost, estimated_cost)
      - total_estimated_cost (float)
      - source (str)
      - warning (optional str if API call failed and fallback was used)
    """
    room_context = room_context or {}
    target_budget = float(room_context.get("room_budget") or room_context.get("project_budget") or 0)
    project_budget = float(room_context.get("project_budget") or 0)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if api_key and api_key != "your_gemini_api_key_here":
        try:
            from google import genai

            client = genai.Client(api_key=api_key)

            with open(image_path, "rb") as img_file:
                encoded_image = base64.b64encode(img_file.read()).decode("utf-8")

            ext = os.path.splitext(image_path)[1].lower()
            mime_type = "image/jpeg"
            if ext == ".png":
                mime_type = "image/png"
            elif ext == ".webp":
                mime_type = "image/webp"

            context_parts = [
                f"Room Name: {room_context.get('name', 'Room')}",
                f"Room Type: {room_context.get('type', 'General')}",
                f"Dimensions: {room_context.get('dimensions', 'Standard')}",
            ]
            if room_context.get("carpet_area"):
                context_parts.append(f"Floor Area: {room_context['carpet_area']:.0f} sq.ft")
            if room_context.get("wall_area"):
                context_parts.append(f"Approx Wall Area: {room_context['wall_area']:.0f} sq.ft")
            if room_context.get("style"):
                context_parts.append(f"Preferred Style: {room_context['style']}")
            if target_budget > 0:
                context_parts.append(
                    f"TARGET ROOM BUDGET: INR ₹{target_budget:,.0f} "
                    f"(Total project budget across {room_context.get('total_rooms', 1)} room(s): ₹{project_budget:,.0f})"
                )
            if room_context.get("requirements"):
                context_parts.append(f"Client Requirements: {room_context['requirements']}")

            context_str = " | ".join(context_parts)

            if target_budget >= 150000:
                min_target = int(round(target_budget * 0.78))
                budget_rule = (
                    f"FULL-SCOPE TURNKEY BUDGET TARGET: Aim for a comprehensive interior transformation totaling "
                    f"between ₹{min_target:,.0f} and ₹{target_budget:,.0f} INR (never exceed ₹{target_budget:,.0f}). "
                    "Inspect the uploaded photo and allocate budget across custom wardrobe/cabinetry/millwork, "
                    "feature wall panelling, false ceiling & cove/COB lighting, flooring or bespoke rugs, "
                    "soft furnishings/drapery, and silk-matte wall finishes matching Indian market rates."
                )
            elif target_budget > 0:
                min_target = int(round(target_budget * 0.75))
                budget_rule = (
                    f"BUDGET CONSTRAINT: Keep total_estimated_cost between ₹{min_target:,.0f} and ₹{target_budget:,.0f} INR "
                    f"(strictly <= ₹{target_budget:,.0f}). Inspect the uploaded photo carefully: preserve existing sound "
                    "surfaces if tight on budget and focus on highest-impact upgrades (walls, accent wall, lighting, drapery)."
                )
            else:
                budget_rule = "Provide realistic Indian INR (₹) market material rates matching the room photo."

            system_instruction = (
                "You are an expert interior architect and Indian quantity surveyor. "
                "Carefully inspect what already exists in the uploaded room photo and address the user's request. "
                f"{budget_rule} "
                "Return accurate JSON with identified_style, 4-5 color_palette swatches with hex codes, "
                "design_summary, built_room_visual_walkthrough describing ONLY the materials included in the BOM, "
                "photorealistic_render_prompt, prioritized room_needs, materials list (category, material_name, quantity, "
                "unit_cost, estimated_cost), and total_estimated_cost."
            )

            prompt_text = user_prompt.strip() if user_prompt else (
                "Inspect this room photo, plan an authentic transformation scaled appropriately to my target budget, "
                "identify the style, list prioritized improvements, and build a realistic INR Bill of Materials."
            )
            prompt_text = f"{context_str}\n\nUser Request: {prompt_text}"

            last_err = None
            for model_name in GEMINI_MODELS:
                try:
                    interaction = client.interactions.create(
                        model=model_name,
                        system_instruction=system_instruction,
                        input=[
                            {"type": "text", "text": prompt_text},
                            {
                                "type": "image",
                                "data": encoded_image,
                                "mime_type": mime_type,
                            },
                        ],
                        response_format={
                            "type": "text",
                            "mime_type": "application/json",
                            "schema": RESPONSE_JSON_SCHEMA,
                        },
                        store=False,
                    )
                    data = _enforce_budget_limit(
                        _extract_json_payload(interaction.output_text),
                        target_budget,
                        project_budget,
                    )
                    source_label = f"Google Gemini API ({model_name})"
                    return {
                        "success": True,
                        "data": data,
                        "raw_response": _with_meta(data, source_label),
                        "source": source_label,
                    }
                except Exception as exc:
                    last_err = exc
                    continue

            raise last_err or RuntimeError("All Gemini models failed.")

        except Exception as e:
            logger.warning(f"Gemini API call failed: {e}. Falling back to budget-aware estimator.")
            return _generate_fallback_analysis(user_prompt, room_context, str(e))

    return _generate_fallback_analysis(user_prompt, room_context, "GEMINI_API_KEY not configured in .env file.")


def _align_fallback_to_target(materials: list, needs: list, target_budget: float, style: str) -> None:
    """
    When target_budget is substantially larger than base turnkey rates (e.g. ₹400k+ for a single room),
    upgrade custom millwork/hardware scope naturally into 82%-92% of target_budget.
    """
    if not target_budget or target_budget < 80000:
        return
    current_total = sum(float(m.get("estimated_cost") or 0) for m in materials)
    if current_total >= target_budget * 0.78:
        return

    desired_total = target_budget * 0.88
    gap = round(desired_total - current_total)
    if gap >= 20000:
        materials.append({
            "category": "Bespoke Joinery",
            "material_name": f"Custom {style} Architectural Built-Ins, Veneer Panelling & Soft-Close Hardware",
            "quantity": "1 package",
            "unit_cost": gap,
            "estimated_cost": gap,
        })
        needs.append("Upgrade custom carpentry, concealed hardware, and architectural millwork finishes.")


def _generate_fallback_analysis(user_prompt: str, room_context: dict = None, note: str = "") -> dict:
    """
    Budget-aware fallback estimator scaled across Tight (<₹60k), Mid (₹60k-₹1.5L),
    and Full Turnkey (>=₹1.5L) Indian interior renovation scopes.
    """
    room_context = room_context or {}
    room_type = (room_context.get("type", "")).lower()
    target_budget = float(room_context.get("room_budget") or room_context.get("project_budget") or 0)
    project_budget = float(room_context.get("project_budget") or 0)
    floor_area = int(round(float(room_context.get("carpet_area") or 0))) or 200
    wall_area = int(round(float(room_context.get("wall_area") or 0))) or 440
    pref_style = _clean_style_label(room_context.get("style") or "")
    has_pref_style = bool((room_context.get("style") or "").strip())

    is_tight_budget = 0 < target_budget < 60000
    is_mid_budget = 60000 <= target_budget < 150000

    if "kitchen" in room_type or "kitchen" in (user_prompt or "").lower():
        style = pref_style if has_pref_style else "Modern Transitional Kitchen"
        palette = ["#F4EFEB (Warm Ivory)", "#4A5568 (Slate Grey)", "#C5A880 (Brushed Brass)", "#2D3748 (Charcoal)"]
        if is_tight_budget:
            summary = "Targeted kitchen refresh focusing on washable paint, patterned backsplash, and task lighting."
            needs = [
                "Apply anti-fungal washable matte acrylic wall paint.",
                "Add glazed ceramic subway backsplash behind cooking zone.",
                "Install warm 3000K under-cabinet LED task lighting.",
            ]
            materials = [
                {"category": "Walls", "material_name": "Anti-Fungal Washable Acrylic Emulsion", "quantity": f"{min(wall_area, 260)} sq.ft", "unit_cost": 32, "estimated_cost": min(wall_area, 260) * 32},
                {"category": "Backsplash", "material_name": "Glazed Ceramic Subway Backsplash Tiles", "quantity": "40 sq.ft", "unit_cost": 95, "estimated_cost": 3800},
                {"category": "Lighting", "material_name": "Warm 3000K LED Under-Cabinet Profile Strips", "quantity": "4 units", "unit_cost": 800, "estimated_cost": 3200},
            ]
        elif is_mid_budget:
            summary = "Functional mid-tier kitchen upgrade adding vitrified floor tiles, quartz counter refresh, and LED task lighting."
            needs = [
                "Lay stain-resistant anti-skid vitrified floor tiles.",
                "Install engineered quartz countertop and satin backsplash tiles.",
                "Layer warm 3000K under-cabinet LED strips and ceiling downlights.",
            ]
            materials = [
                {"category": "Flooring", "material_name": "Anti-Skid Glazed Vitrified Tiles (600x1200mm)", "quantity": f"{floor_area} sq.ft", "unit_cost": 105, "estimated_cost": floor_area * 105},
                {"category": "Countertop", "material_name": "Engineered Quartz Stone Countertop (20mm)", "quantity": "48 sq.ft", "unit_cost": 320, "estimated_cost": 15360},
                {"category": "Backsplash", "material_name": "Moroccan / Satin Ceramic Dado Tiles", "quantity": "45 sq.ft", "unit_cost": 135, "estimated_cost": 6075},
                {"category": "Cabinetry", "material_name": "Modular Shutter Laminate Refacing & Soft-Close Hinges", "quantity": "1 set", "unit_cost": 28000, "estimated_cost": 28000},
                {"category": "Lighting", "material_name": "Warm 3000K High-CRI LED Profiles & Recessed Spots", "quantity": "6 units", "unit_cost": 900, "estimated_cost": 5400},
                {"category": "Walls", "material_name": "Anti-Fungal Washable Acrylic Emulsion", "quantity": f"{min(wall_area, 320)} sq.ft", "unit_cost": 36, "estimated_cost": min(wall_area, 320) * 36},
            ]
        else:
            summary = (
                f"Full turnkey {floor_area} sq.ft {style} kitchen overhaul combining HDHMR modular cabinetry, "
                "engineered quartz counters, dado tiling, false ceiling task lighting, and anti-skid flooring."
            )
            needs = [
                "Build moisture-resistant BWR/HDHMR base and overhead modular cabinetry with tall pantry pull-outs.",
                "Install seamless engineered quartz stone countertop and matching glazed ceramic dado.",
                "Upgrade floor finish with anti-skid vitrified tiles and moisture-resistant gypsum lighting ceiling.",
                "Finish exposed walls with anti-fungal scrubbable acrylic emulsion.",
            ]
            materials = [
                {"category": "Cabinetry", "material_name": "Moisture-Resistant HDHMR Modular Base & Overhead Cabinets + Tall Unit", "quantity": "75 sq.ft", "unit_cost": 1550, "estimated_cost": 116250},
                {"category": "Hardware", "material_name": "Soft-Close Tandem Drawers, Corner Carousel & Oil Pull-Out Fittings", "quantity": "1 set", "unit_cost": 34000, "estimated_cost": 34000},
                {"category": "Countertop", "material_name": "Calacatta / Engineered Quartz Worktop (20mm Edge Polished)", "quantity": "55 sq.ft", "unit_cost": 420, "estimated_cost": 23100},
                {"category": "Flooring", "material_name": "Anti-Skid Matte Vitrified Floor Tiles (600x1200mm)", "quantity": f"{floor_area} sq.ft", "unit_cost": 125, "estimated_cost": floor_area * 125},
                {"category": "Backsplash", "material_name": "Large-Format Porcelain Dado Tiles", "quantity": "45 sq.ft", "unit_cost": 160, "estimated_cost": 7200},
                {"category": "Ceiling & Lights", "material_name": "Moisture-Resistant Gypsum Ceiling + Linear Profile & COB Lights", "quantity": f"{floor_area} sq.ft", "unit_cost": 130, "estimated_cost": floor_area * 130},
                {"category": "Walls", "material_name": "Washable Anti-Fungal Royal Matte Emulsion", "quantity": f"{min(wall_area, 340)} sq.ft", "unit_cost": 38, "estimated_cost": min(wall_area, 340) * 38},
            ]
        render_prompt = (
            f"Architectural interior photography, ultra-realistic 8k render of a {style} modular kitchen, "
            "quartz countertop, matte fluted cabinetry, porcelain backsplash, warm 3000K task lighting --ar 16:9"
        )

    elif "bed" in room_type or "bed" in (user_prompt or "").lower():
        style = pref_style if has_pref_style else "Warm Minimalist Bedroom"
        palette = ["#F5F1EB (Warm Ivory)", "#A9684D (Terracotta Accent)", "#D4C5B9 (Muted Sand)", "#302D29 (Charcoal)"]
        if is_tight_budget:
            summary = f"Budget-focused {floor_area} sq.ft bedroom refresh highlighting wall paint, headboard accent wall, and warm bedside lighting."
            needs = [
                "Apply low-VOC matte ivory wall emulsion for a calm backdrop.",
                "Add a textured or fluted headboard feature wall.",
                "Install warm 3000K bedside sconces and recessed downlights.",
            ]
            materials = [
                {"category": "Walls", "material_name": "Low-VOC Velvet Matte Wall Emulsion", "quantity": f"{wall_area} sq.ft", "unit_cost": 28, "estimated_cost": wall_area * 28},
                {"category": "Accent Wall", "material_name": "Textured / Fluted MDF Headboard Feature Panels", "quantity": "60 sq.ft", "unit_cost": 150, "estimated_cost": 9000},
                {"category": "Lighting", "material_name": "Warm 3000K Recessed COB Downlights & Bedside Sconces", "quantity": "6 units", "unit_cost": 750, "estimated_cost": 4500},
                {"category": "Furnishings", "material_name": "Sheer & Blackout Cotton-Linen Curtains with Rod Hardware", "quantity": "1 set", "unit_cost": 7500, "estimated_cost": 7500},
            ]
        elif is_mid_budget:
            summary = f"Balanced {floor_area} sq.ft bedroom makeover adding wood-finish flooring, fluted headboard panelling, false ceiling cove, and lighting."
            needs = [
                "Lay warm wood-finish vitrified planks for cozy bedroom texture.",
                "Create a fluted walnut/fabric headboard feature wall with bedside sconces.",
                "Install perimeter gypsum cove ceiling and low-VOC matte wall paint.",
            ]
            materials = [
                {"category": "Flooring", "material_name": "Nordic Oak Wood-Finish Vitrified Planks (200x1200mm)", "quantity": f"{floor_area} sq.ft", "unit_cost": 105, "estimated_cost": floor_area * 105},
                {"category": "Accent Wall", "material_name": "Walnut Fluted Headboard Feature Panels & Profile LED", "quantity": "75 sq.ft", "unit_cost": 210, "estimated_cost": 15750},
                {"category": "False Ceiling", "material_name": "Perimeter Gypsum Cove Ceiling with Warm LED Strip", "quantity": f"{floor_area} sq.ft", "unit_cost": 95, "estimated_cost": floor_area * 95},
                {"category": "Lighting", "material_name": "Dimmable Recessed COB Downlights & Warm Bedside Sconces", "quantity": "8 units", "unit_cost": 850, "estimated_cost": 6800},
                {"category": "Walls", "material_name": "Low-VOC Velvet Matt Wall Paint", "quantity": f"{wall_area} sq.ft", "unit_cost": 32, "estimated_cost": wall_area * 32},
                {"category": "Soft Furnishings", "material_name": "Dual-Track Sheer & Blackout Drapery Set", "quantity": "1 set", "unit_cost": 12000, "estimated_cost": 12000},
            ]
        else:
            summary = (
                f"Complete turnkey {floor_area} sq.ft {style} bedroom transformation featuring a floor-to-ceiling wardrobe, "
                "custom upholstered bed joinery, fluted accent headboard wall, gypsum cove ceiling, and warm wood-tone flooring."
            )
            needs = [
                "Fabricate a floor-to-ceiling HDHMR wardrobe with fluted laminate/veneer shutters and loft storage.",
                "Build a custom upholstered platform bedframe with floating side tables and warm power niches.",
                "Frame the headboard wall in fluted walnut panelling and finish perimeter walls in low-VOC silk matte paint.",
                "Install wood-finish vitrified/engineered flooring, gypsum cove false ceiling, layered 3000K lighting, and linen drapery.",
            ]
            materials = [
                {"category": "Wardrobe", "material_name": "Floor-to-Ceiling HDHMR Sliding Wardrobe with Loft & Fluted Laminate", "quantity": "80 sq.ft", "unit_cost": 1450, "estimated_cost": 116000},
                {"category": "Bed & Joinery", "material_name": "Custom Upholstered Platform Bedframe with Hydraulic Storage & Side Tables", "quantity": "1 set", "unit_cost": 56000, "estimated_cost": 56000},
                {"category": "Accent Wall", "material_name": "Walnut Fluted Moulding & Upholstered Headboard Feature Wall", "quantity": "75 sq.ft", "unit_cost": 280, "estimated_cost": 21000},
                {"category": "Flooring", "material_name": "Nordic Oak Wood-Finish Vitrified Planks (200x1200mm)", "quantity": f"{floor_area} sq.ft", "unit_cost": 140, "estimated_cost": floor_area * 140},
                {"category": "False Ceiling", "material_name": "Saint-Gobain Gypsum Cove False Ceiling & Curtain Pelmet", "quantity": f"{floor_area} sq.ft", "unit_cost": 115, "estimated_cost": floor_area * 115},
                {"category": "Lighting", "material_name": "Dimmable COB Downlights, Hanging Bedside Pendants & Warm Cove Strips", "quantity": "10 units", "unit_cost": 1250, "estimated_cost": 12500},
                {"category": "Walls", "material_name": "Low-VOC Royal Silk Matte Wall Paint", "quantity": f"{wall_area} sq.ft", "unit_cost": 36, "estimated_cost": wall_area * 36},
                {"category": "Soft Furnishings", "material_name": "Dual-Track Sheer & Blackout Linen Drapery + Hand-Tufted Area Rug", "quantity": "1 set", "unit_cost": 16500, "estimated_cost": 16500},
            ]
        render_prompt = (
            f"Architectural photography of a completed {style} bedroom, custom upholstered bed, floor-to-ceiling fluted wardrobe, "
            "warm wood-toned flooring, gypsum cove lighting, 3000K bedside pendants, linen curtains, 8k --ar 16:9"
        )

    else:
        style = pref_style if has_pref_style else "Warm Luxury Contemporary"
        is_traditional = "trad" in style.lower() or "classic" in style.lower()
        palette = (
            ["#F7F2EA (Warm Cream)", "#8B5E3C (Teak Wood)", "#B67352 (Terracotta)", "#3B322C (Espresso)"]
            if is_traditional
            else ["#F8F5F0 (Soft Alabaster)", "#A9684D (Terracotta)", "#302D29 (Rich Charcoal)", "#D2BA8E (Champagne Gold)"]
        )
        accent_item = (
            "Teak Wood Wainscoting & Classic Wall Moulding Trim"
            if is_traditional
            else "Fluted Oak & Terracotta Media Feature Wall Panels"
        )
        if is_tight_budget:
            summary = f"Focused {floor_area} sq.ft refresh upgrading wall paint, main feature wall millwork, and warm 3000K lighting."
            needs = [
                "Refresh perimeter walls with washable silk-matte interior emulsion.",
                f"Highlight the main focal wall using {accent_item.lower()}.",
                "Layer warm 3000K ceiling spotlights and accent wall sconces.",
            ]
            materials = [
                {"category": "Walls", "material_name": "Luxury Silk Matte Interior Emulsion (Warm Ivory)", "quantity": f"{wall_area} sq.ft", "unit_cost": 28, "estimated_cost": wall_area * 28},
                {"category": "Feature Wall", "material_name": accent_item, "quantity": "80 sq.ft", "unit_cost": 140, "estimated_cost": 11200},
                {"category": "Lighting", "material_name": "Warm 3000K COB Spotlights & Wall Sconces", "quantity": "6 sets", "unit_cost": 950, "estimated_cost": 5700},
            ]
        elif is_mid_budget:
            summary = f"Balanced {floor_area} sq.ft upgrade pairing wood-tone flooring, feature wall panelling, perimeter ceiling lighting, and silk-matte walls."
            needs = [
                "Upgrade floor surfaces with wood-finish or matte large-format vitrified tiles.",
                f"Build a focal wall with {accent_item.lower()}.",
                "Add perimeter LED cove ceiling and dimmable 3000K spot lighting.",
            ]
            materials = [
                {"category": "Flooring", "material_name": "Warm Wood-Finish Vitrified Planks (200x1200mm)", "quantity": f"{floor_area} sq.ft", "unit_cost": 105, "estimated_cost": floor_area * 105},
                {"category": "Feature Wall", "material_name": accent_item, "quantity": "90 sq.ft", "unit_cost": 195, "estimated_cost": 17550},
                {"category": "False Ceiling", "material_name": "Perimeter Gypsum False Ceiling with LED Cove Channel", "quantity": f"{floor_area} sq.ft", "unit_cost": 95, "estimated_cost": floor_area * 95},
                {"category": "Lighting", "material_name": "Warm 3000K COB Downlights & Accent Sconces", "quantity": "8 sets", "unit_cost": 1100, "estimated_cost": 8800},
                {"category": "Walls", "material_name": "Luxury Silk Matt Interior Emulsion", "quantity": f"{wall_area} sq.ft", "unit_cost": 32, "estimated_cost": wall_area * 32},
                {"category": "Soft Furnishings", "material_name": "Sheer & Textured Linen Drapery + Statement Rug", "quantity": "1 set", "unit_cost": 14000, "estimated_cost": 14000},
            ]
        else:
            summary = (
                f"Full turnkey {floor_area} sq.ft {style} renovation featuring custom focal console millwork, "
                "marble-finish vitrified flooring, gypsum cove ceiling with magnetic track lighting, and layered drapery."
            )
            needs = [
                "Install large-format marble or wood-finish vitrified flooring for seamless continuity.",
                f"Build custom media/display cabinetry alongside {accent_item.lower()}.",
                "Construct gypsum perimeter false ceiling with magnetic track lighting, chandelier/pendants, and warm cove LEDs.",
                "Finish walls with royal silk-matte emulsion and full-height linen drapery.",
            ]
            materials = [
                {"category": "Custom Millwork", "material_name": f"Bespoke {style} Media Console, Credenza & Display Cabinetry", "quantity": "65 sq.ft", "unit_cost": 1500, "estimated_cost": 97500},
                {"category": "Feature Wall", "material_name": accent_item, "quantity": "100 sq.ft", "unit_cost": 260, "estimated_cost": 26000},
                {"category": "Flooring", "material_name": "Statuario / Heritage Marble-Finish Large Vitrified Slabs", "quantity": f"{floor_area} sq.ft", "unit_cost": 155, "estimated_cost": floor_area * 155},
                {"category": "False Ceiling", "material_name": "Saint-Gobain Gypsum False Ceiling with Recessed Cove & Curtain Pelmet", "quantity": f"{floor_area} sq.ft", "unit_cost": 115, "estimated_cost": floor_area * 115},
                {"category": "Lighting", "material_name": "Architectural Magnetic Track System, Brass Chandelier & Warm COBs", "quantity": "1 system", "unit_cost": 26000, "estimated_cost": 26000},
                {"category": "Walls", "material_name": "Luxury Royal Silk Matte Interior Emulsion", "quantity": f"{wall_area} sq.ft", "unit_cost": 36, "estimated_cost": wall_area * 36},
                {"category": "Soft Furnishings", "material_name": "Full-Height Linen Drapery, Sheers & Hand-Woven Rug", "quantity": "1 set", "unit_cost": 22000, "estimated_cost": 22000},
            ]
        render_prompt = (
            f"Architectural interior photo of a completed {style} room, custom cabinetry and {accent_item.lower()}, "
            "large marble-finish tiles, gypsum cove ceiling, magnetic track lighting, 8k photorealistic --ar 16:9"
        )

    _align_fallback_to_target(materials, needs, target_budget, style)

    data = _enforce_budget_limit(
        {
            "identified_style": style,
            "color_palette": palette,
            "design_summary": summary,
            "built_room_visual_walkthrough": "",
            "photorealistic_render_prompt": render_prompt,
            "room_needs": needs,
            "materials": materials,
            "total_estimated_cost": 0,
        },
        target_budget,
        project_budget,
    )

    kept_summary = ", ".join(f"{m['material_name']} ({m['category']})" for m in data["materials"])
    data["built_room_visual_walkthrough"] = (
        f"Once completed in a cohesive {data['identified_style']} style, this {floor_area} sq.ft room brings together "
        f"{kept_summary}, keeping the total estimated finish & joinery cost at ₹{data['total_estimated_cost']:,.0f}."
    )

    source_label = "DesignNest Fallback Estimator"
    warning_msg = note or "Gemini API unavailable; generated a budget-scoped offline estimate."
    return {
        "success": True,
        "data": data,
        "raw_response": _with_meta(data, source_label, warning_msg),
        "source": source_label,
        "warning": warning_msg,
    }