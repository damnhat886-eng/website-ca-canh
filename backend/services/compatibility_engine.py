from typing import Any, Optional

from backend.db import DatabaseWrapper

STATUS_RANK = {
    "COMPATIBLE": 0,
    "WARNING": 1,
    "INCOMPATIBLE": 2,
}

TEMPERAMENT_LABELS = {
    "PEACEFUL": "Hiền lành",
    "SEMI_AGGRESSIVE": "Bán hung dữ",
    "AGGRESSIVE": "Hung dữ",
}


def _worst_status(a: str, b: str) -> str:
    return a if STATUS_RANK.get(a, 0) >= STATUS_RANK.get(b, 0) else b


def _fetch_fish_with_profiles(db: DatabaseWrapper, product_ids: list[int]) -> list[dict[str, Any]]:
    if not product_ids:
        return []
    unique_ids = list(dict.fromkeys(int(pid) for pid in product_ids))
    placeholders = ",".join("?" for _ in unique_ids)
    sql = f"""
        SELECT p.id, p.name, p.price, p.stock_quantity, p.image_url,
               c.name AS category_name, c.type AS category_type,
               f.scientific_name, f.min_ph, f.max_ph, f.min_temp, f.max_temp,
               f.temperament, f.max_size_cm
        FROM products p
        JOIN categories c ON c.id = p.category_id
        LEFT JOIN fish_biological_profiles f ON f.product_id = p.id
        WHERE p.id IN ({placeholders})
    """
    rows = db.fetchall(sql, unique_ids)
    # Keep only fish products (those with biological profiles or FISH category)
    return [r for r in rows if r.get("category_type") == "FISH" or r.get("scientific_name")]


def _fetch_rules_map(db: DatabaseWrapper, fish_ids: list[int]) -> dict[tuple[int, int], dict[str, Any]]:
    if len(fish_ids) < 2:
        return {}
    placeholders = ",".join("?" for _ in fish_ids)
    sql = f"""
        SELECT id, species_a_id, species_b_id, status, reason
        FROM compatibility_rules
        WHERE species_a_id IN ({placeholders})
          AND species_b_id IN ({placeholders})
    """
    rows = db.fetchall(sql, fish_ids + fish_ids)
    rules: dict[tuple[int, int], dict[str, Any]] = {}
    for row in rows:
        a, b = int(row["species_a_id"]), int(row["species_b_id"])
        pair = (min(a, b), max(a, b))
        rules[pair] = row
    return rules


def evaluate_pair(
    fish_a: dict[str, Any],
    fish_b: dict[str, Any],
    explicit_rule: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Evaluate biological and rule-based compatibility between two fish species."""
    reasons: list[str] = []
    status = "COMPATIBLE"

    if explicit_rule:
        rule_status = explicit_rule["status"]
        status = _worst_status(status, rule_status)
        if explicit_rule.get("reason"):
            reasons.append(explicit_rule["reason"])

    has_bio_a = fish_a.get("min_ph") is not None
    has_bio_b = fish_b.get("min_ph") is not None

    if has_bio_a and has_bio_b:
        # 1. pH compatibility
        overlap_min_ph = max(float(fish_a["min_ph"]), float(fish_b["min_ph"]))
        overlap_max_ph = min(float(fish_a["max_ph"]), float(fish_b["max_ph"]))
        if overlap_min_ph > overlap_max_ph:
            status = _worst_status(status, "INCOMPATIBLE")
            reasons.append(
                f"Xung khắc độ pH: {fish_a['name']} cần pH {fish_a['min_ph']}–{fish_a['max_ph']}, "
                f"còn {fish_b['name']} cần pH {fish_b['min_ph']}–{fish_b['max_ph']}."
            )
        elif (overlap_max_ph - overlap_min_ph) < 0.35 and status == "COMPATIBLE":
            status = _worst_status(status, "WARNING")
            reasons.append(
                f"Khoảng pH giao nhau khá hẹp ({overlap_min_ph:.1f}–{overlap_max_ph:.1f}), cần kiểm tra pH định kỳ."
            )

        # 2. Temperature compatibility
        overlap_min_t = max(float(fish_a["min_temp"]), float(fish_b["min_temp"]))
        overlap_max_t = min(float(fish_a["max_temp"]), float(fish_b["max_temp"]))
        if overlap_min_t > overlap_max_t:
            status = _worst_status(status, "INCOMPATIBLE")
            reasons.append(
                f"Xung khắc nhiệt độ: {fish_a['name']} sống ở {fish_a['min_temp']}–{fish_a['max_temp']}°C, "
                f"còn {fish_b['name']} sống ở {fish_b['min_temp']}–{fish_b['max_temp']}°C."
            )
        elif (overlap_max_t - overlap_min_t) < 2.0 and status == "COMPATIBLE":
            status = _worst_status(status, "WARNING")
            reasons.append(
                f"Biên độ nhiệt độ chung hẹp ({overlap_min_t:.0f}–{overlap_max_t:.0f}°C), nên dùng sưởi ổn định nhiệt."
            )

        # 3. Temperament & Size ratio
        ta = fish_a["temperament"]
        tb = fish_b["temperament"]
        sa = int(fish_a["max_size_cm"])
        sb = int(fish_b["max_size_cm"])
        ratio = max(sa, sb) / max(1, min(sa, sb))

        if {ta, tb} == {"AGGRESSIVE", "PEACEFUL"}:
            status = _worst_status(status, "INCOMPATIBLE")
            aggr = fish_a["name"] if ta == "AGGRESSIVE" else fish_b["name"]
            peace = fish_b["name"] if ta == "AGGRESSIVE" else fish_a["name"]
            reasons.append(f"Xung khắc tập tính: {aggr} (Hung dữ) dễ tấn công hoặc nuốt {peace} (Hiền lành).")
        elif ta == "AGGRESSIVE" and tb == "AGGRESSIVE":
            status = _worst_status(status, "WARNING")
            reasons.append("Cả hai loài đều có tập tính hung dữ, cần bể dung tích lớn và nhiều vật cản/hang trú ẩn.")
        elif "SEMI_AGGRESSIVE" in (ta, tb) and "PEACEFUL" in (ta, tb):
            if ratio >= 2.5:
                status = _worst_status(status, "INCOMPATIBLE")
                reasons.append(
                    f"Chênh lệch kích thước quá lớn ({sa}cm vs {sb}cm) kèm tập tính bán hung dữ, có nguy cơ rượt đuổi hoặc ăn thịt."
                )
            elif status == "COMPATIBLE":
                status = _worst_status(status, "WARNING")
                reasons.append("Có sự chênh lệch tập tính (Bán hung dữ vs Hiền lành), nên trồng thêm cây thủy sinh che chắn.")
        elif ratio >= 3.5 and status == "COMPATIBLE" and not explicit_rule:
            status = _worst_status(status, "WARNING")
            reasons.append(f"Chênh lệch kích thước tối đa lớn ({sa}cm vs {sb}cm), cần quan sát khi cho ăn.")

    if not reasons:
        reasons.append("Các thông số pH, nhiệt độ và tập tính tương đồng, có thể nuôi chung ổn định.")

    return {
        "species_a": {"id": fish_a["id"], "name": fish_a["name"], "image_url": fish_a["image_url"]},
        "species_b": {"id": fish_b["id"], "name": fish_b["name"], "image_url": fish_b["image_url"]},
        "status": status,
        "source": "RULE+BIOLOGY" if explicit_rule else "BIOLOGY_ENGINE",
        "reasons": reasons,
    }


def _recommend_accessories(
    db: DatabaseWrapper,
    fishes: list[dict[str, Any]],
    overall_status: str,
    safe_ph: Optional[dict[str, float]],
    safe_temp: Optional[dict[str, float]],
) -> list[dict[str, Any]]:
    """Suggest suitable aquatic accessories based on selected fish species & tank conditions."""
    accessories = db.fetchall(
        """
        SELECT p.id, p.name, p.price, p.stock_quantity, p.image_url, p.description, c.name AS category_name
        FROM products p
        JOIN categories c ON c.id = p.category_id
        WHERE c.type = 'ACCESSORY' AND p.stock_quantity > 0
        ORDER BY p.id ASC
        """
    )
    if not accessories:
        return []

    max_fish_size = max((int(f.get("max_size_cm") or 5) for f in fishes), default=5)
    has_aggressive = any(f.get("temperament") in ("AGGRESSIVE", "SEMI_AGGRESSIVE") for f in fishes)
    avg_min_temp = sum(float(f.get("min_temp") or 24) for f in fishes) / max(1, len(fishes))
    has_bottom_or_shrimp = any(
        any(k in (f.get("name", "") + " " + f.get("category_name", "")).lower() for k in ("tép", "chuột", "tỳ bà", "pleco", "cory"))
        for f in fishes
    )

    scored: list[tuple[int, str, dict[str, Any]]] = []
    for acc in accessories:
        text = f"{acc['name']} {acc['category_name']} {acc.get('description') or ''}".lower()
        score = 0
        reason = ""

        if ("sưởi" in text or "heater" in text) and (avg_min_temp >= 23.5 or (safe_temp and safe_temp["min"] >= 23)):
            score = 95
            reason = "Giữ ổn định nhiệt độ nước ấm cho các loài cá nhiệt đới đã chọn."
        elif ("test" in text or "đo ph" in text or "ph" in text or "vi sinh" in text) and (
            overall_status != "COMPATIBLE" or (safe_ph and (safe_ph["max"] - safe_ph["min"]) <= 1.0)
        ):
            score = 92
            reason = "Hỗ trợ kiểm soát và ổn định dải pH giao thoa cho đàn cá."
        elif ("lũa" in text or "hang" in text or "rêu" in text or "dương xỉ" in text or "ráy" in text) and has_aggressive:
            score = 90
            reason = "Tạo không gian ẩn nấp và chia lãnh thổ, giảm căng thẳng giữa các loài cá."
        elif ("lọc thùng" in text or "lọc tràn" in text or "vật liệu lọc" in text) and max_fish_size >= 12:
            score = 88
            reason = f"Đảm bảo công suất lọc sinh học cho loài cá kích thước lớn (tới {max_fish_size}cm)."
        elif ("lọc" in text or "sủi" in text) and max_fish_size < 12:
            score = 84
            reason = "Duy trì dòng chảy nhẹ và oxy hòa tan ổn định cho bể cá cảnh."
        elif ("thức ăn" in text or "cám" in text) and (has_bottom_or_shrimp or len(fishes) >= 1):
            score = 80
            reason = "Bổ sung dinh dưỡng chuyên biệt phù hợp với đàn cá trong bể."
        elif "khử clo" in text or "vi sinh" in text:
            score = 78
            reason = "Thiết yếu khi thiết lập bể mới hoặc thả thêm cá mới."

        if score > 0:
            item = dict(acc)
            item["recommend_reason"] = reason
            scored.append((score, reason, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [x[2] for x in scored[:4]]


def check_compatibility(
    db: DatabaseWrapper,
    product_ids: list[int],
    tank_ph: Optional[float] = None,
    tank_temp: Optional[float] = None,
) -> dict[str, Any]:
    """Full Compatibility Engine entry point for Advisor & Cart conflict checking."""
    fishes = _fetch_fish_with_profiles(db, product_ids)
    fish_ids = [int(f["id"]) for f in fishes]
    rules_map = _fetch_rules_map(db, fish_ids)

    pair_results: list[dict[str, Any]] = []
    tank_warnings: list[dict[str, Any]] = []
    overall_status = "COMPATIBLE"

    # Pairwise checks
    for i in range(len(fishes)):
        for j in range(i + 1, len(fishes)):
            fa, fb = fishes[i], fishes[j]
            pair_key = (min(int(fa["id"]), int(fb["id"])), max(int(fa["id"]), int(fb["id"])))
            res = evaluate_pair(fa, fb, rules_map.get(pair_key))
            pair_results.append(res)
            overall_status = _worst_status(overall_status, res["status"])

    # Safe overlapping water parameter window across all selected fish
    safe_ph = None
    safe_temp = None
    bio_fishes = [f for f in fishes if f.get("min_ph") is not None]
    if bio_fishes:
        min_ph = max(float(f["min_ph"]) for f in bio_fishes)
        max_ph = min(float(f["max_ph"]) for f in bio_fishes)
        min_t = max(float(f["min_temp"]) for f in bio_fishes)
        max_t = min(float(f["max_temp"]) for f in bio_fishes)
        safe_ph = {"min": round(min_ph, 2), "max": round(max_ph, 2), "valid": min_ph <= max_ph}
        safe_temp = {"min": round(min_t, 1), "max": round(max_t, 1), "valid": min_t <= max_t}

    # Check against customer's current tank parameters if supplied
    if tank_ph is not None:
        for f in bio_fishes:
            if tank_ph < float(f["min_ph"]) or tank_ph > float(f["max_ph"]):
                overall_status = _worst_status(overall_status, "INCOMPATIBLE")
                tank_warnings.append(
                    {
                        "fish_id": f["id"],
                        "fish_name": f["name"],
                        "type": "PH",
                        "message": f"{f['name']} thích hợp pH {f['min_ph']}–{f['max_ph']}, bể của bạn đang ở mức pH {tank_ph}.",
                    }
                )
    if tank_temp is not None:
        for f in bio_fishes:
            if tank_temp < float(f["min_temp"]) or tank_temp > float(f["max_temp"]):
                overall_status = _worst_status(overall_status, "INCOMPATIBLE")
                tank_warnings.append(
                    {
                        "fish_id": f["id"],
                        "fish_name": f["name"],
                        "type": "TEMP",
                        "message": f"{f['name']} cần nhiệt độ {f['min_temp']}–{f['max_temp']}°C, bể của bạn đang ở {tank_temp}°C.",
                    }
                )

    accessories = _recommend_accessories(db, fishes, overall_status, safe_ph, safe_temp)

    if not fishes:
        summary = "Chưa có loài cá cảnh nào được chọn để kiểm tra."
    elif len(fishes) == 1 and not tank_warnings:
        summary = f"Đã kiểm tra hồ sơ sinh học của {fishes[0]['name']}. Chọn thêm loài khác để đối chiếu độ tương thích."
    elif overall_status == "COMPATIBLE":
        summary = "Tuyệt vời! Các loài cá đã chọn hoàn toàn tương thích về thông số nước và tập tính."
    elif overall_status == "WARNING":
        summary = "Cảnh báo nhẹ: Các loài cá có thể nuôi chung nhưng cần lưu ý điều chỉnh môi trường và không gian bể."
    else:
        summary = "Cảnh báo xung khắc nghiêm trọng! Không nên thả chung các loài cá này trong cùng một bể."

    return {
        "overall_status": overall_status,
        "summary": summary,
        "fish_count": len(fishes),
        "fishes": fishes,
        "safe_ph_range": safe_ph,
        "safe_temp_range": safe_temp,
        "pair_results": pair_results,
        "tank_warnings": tank_warnings,
        "recommended_accessories": accessories,
    }
