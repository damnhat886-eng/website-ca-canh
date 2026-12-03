import json
import os
import re
import unicodedata
import urllib.request
from typing import Any, Optional

from backend.db import DatabaseWrapper
from backend.services.compatibility_engine import TEMPERAMENT_LABELS, check_compatibility


def _strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def _extract_tank_volume_liters(msg: str) -> tuple[Optional[float], Optional[str]]:
    lower = _strip_accents(msg)
    # Match 3D dimensions like 55x45x40, 60*40*40, 80 x 40 x 45
    dim3 = re.search(r"(\d+(?:[.,]\d+)?)\s*[x×*]\s*(\d+(?:[.,]\d+)?)\s*[x×*]\s*(\d+(?:[.,]\d+)?)", lower)
    if dim3:
        l = float(dim3.group(1).replace(",", "."))
        w = float(dim3.group(2).replace(",", "."))
        h = float(dim3.group(3).replace(",", "."))
        # Heuristic: if values look like cm (>= 10), convert cm^3 -> liters
        if l >= 10 and w >= 10 and h >= 10:
            liters = round((l * w * h) / 1000.0, 1)
            return liters, f"{int(l) if l.is_integer() else l}×{int(w) if w.is_integer() else w}×{int(h) if h.is_integer() else h} cm"

    lit_match = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:lit|l\b)", lower)
    if lit_match:
        liters = float(lit_match.group(1).replace(",", "."))
        if 5 <= liters <= 10000:
            return liters, f"{int(liters) if liters.is_integer() else liters} lít"

    return None, None


def _estimate_stocking_count(fish: dict[str, Any], liters: float) -> tuple[int, int, int]:
    """Estimate (min_count, max_count, liters_per_fish) using biological size & waste load."""
    size_cm = int(fish.get("max_size_cm") or 6)
    name_norm = _strip_accents(fish.get("name", ""))

    if "ca vang" in name_norm or "oranda" in name_norm or "ranchu" in name_norm:
        l_per_fish = 35
    elif "koi" in name_norm or size_cm >= 30:
        l_per_fish = 120
    elif size_cm >= 15:
        l_per_fish = 35
    elif size_cm >= 10:
        l_per_fish = 15
    elif size_cm >= 6:
        l_per_fish = 6
    else:
        l_per_fish = 3

    net_liters = liters * 0.85  # Account for substrate, decor, and water line below rim
    max_cnt = max(1, int(net_liters // l_per_fish))
    min_cnt = max(1, int((net_liters * 0.75) // l_per_fish))
    if "ca vang" in name_norm and liters >= 80 and max_cnt == 2:
        max_cnt = 3
    return min_cnt, max_cnt, l_per_fish


def _extract_water_params(msg: str) -> tuple[Optional[float], Optional[float], Optional[int]]:
    lower = _strip_accents(msg)
    ph_val: Optional[float] = None
    temp_val: Optional[float] = None
    max_size: Optional[int] = None

    ph_match = re.search(r"\bph\s*[:=]?\s*(\d+(?:[.,]\d+)?)", lower)
    if ph_match:
        val = float(ph_match.group(1).replace(",", "."))
        if 4.0 <= val <= 9.5:
            ph_val = val

    temp_match = re.search(r"(?:nhiet\s*do|temp(?:erature)?|nuoc)?\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(?:°c|do\s*c|do\b|c\b)", lower)
    if temp_match:
        val = float(temp_match.group(1).replace(",", "."))
        if 10.0 <= val <= 36.0:
            temp_val = val

    size_match = re.search(r"(?:duoi|nho\s*hon|<=?)\s*(\d+)\s*cm", lower)
    if size_match:
        max_size = int(size_match.group(1))

    return ph_val, temp_val, max_size


def _find_mentioned_fish(db: DatabaseWrapper, msg: str) -> list[dict[str, Any]]:
    norm_msg = _strip_accents(msg)
    fishes = db.fetchall(
        """
        SELECT p.id, p.name, p.price, p.stock_quantity, p.image_url,
               f.scientific_name, f.min_ph, f.max_ph, f.min_temp, f.max_temp, f.temperament, f.max_size_cm
        FROM products p
        JOIN categories c ON c.id = p.category_id
        JOIN fish_biological_profiles f ON f.product_id = p.id
        WHERE c.type = 'FISH'
        ORDER BY p.id ASC
        """
    )

    # Custom Vietnamese aliases so short queries like "betta", "bảy màu", "cá dĩa", "neon", "oscar", "cá vàng" match accurately
    alias_keywords = [
        ("betta", ["betta"]),
        ("bay mau", ["bay mau", "guppy"]),
        ("neon", ["neon"]),
        ("soc dau do", ["soc dau do", "rummy nose"]),
        ("ca dia", ["ca dia", "discus"]),
        ("ong tien", ["ong tien", "angelfish"]),
        ("ca vang", ["ca vang", "oranda", "ranchu"]),
        ("ca koi", ["ca koi", "koi"]),
        ("tu van", ["tu van", "tiger barb"]),
        ("tam giac", ["tam giac", "rasbora"]),
        ("oscar", ["oscar", "tai tuong chau phi"]),
        ("la han", ["la han", "flowerhorn"]),
        ("ngan long", ["ngan long", "arowana", "ca rong"]),
        ("ali vang", ["ali vang", "yellow lab"]),
        ("chuot panda", ["chuot panda", "corydoras", "ca chuot"]),
        ("otocinclus", ["otocinclus", "oc tieu"]),
        ("ty ba", ["ty ba", "pleco"]),
        ("tep", ["tep", "cherry shrimp"]),
        ("mun", ["mun do", "platy"]),
        ("molly", ["molly", "tran chau den"]),
        ("duoi kiem", ["duoi kiem", "swordtail"]),
        ("phuong hoang", ["phuong hoang", "blue ram"]),
        ("heo he", ["heo he", "clown loach"]),
        ("hong nhung", ["hong nhung", "serpae"]),
        ("anh dao", ["anh dao", "cherry barb"]),
        ("ngua van", ["ngua van", "danio"]),
        ("tai tuong duoi xanh", ["tai tuong duoi xanh", "dwarf gourami"]),
        ("sac gam", ["sac gam", "pearl gourami"]),
    ]

    matched: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    matched_alias_groups: set[str] = set()

    for f in fishes:
        norm_name = _strip_accents(f["name"])
        short_vn = norm_name.split("(")[0].strip()
        short_no_prefix = re.sub(r"^(ca|tep)\s+", "", short_vn)
        sci_norm = _strip_accents(f["scientific_name"] or "")

        is_hit = False
        alias_group = ""
        if short_no_prefix and len(short_no_prefix) >= 3 and short_no_prefix in norm_msg:
            is_hit = True
        elif sci_norm and sci_norm in norm_msg:
            is_hit = True
        else:
            for grp, kws in alias_keywords:
                if any(kw in norm_name for kw in kws) and any(kw in norm_msg for kw in kws):
                    if grp not in matched_alias_groups:
                        is_hit = True
                        alias_group = grp
                    break

        if is_hit and f["id"] not in seen_ids:
            matched.append(f)
            seen_ids.add(f["id"])
            if alias_group:
                matched_alias_groups.add(alias_group)

    return matched[:4]


def _call_gemini_if_configured(user_message: str, structured_context: str) -> Optional[str]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    prompt = (
        "Bạn là AquaBot — trợ lý tư vấn cá cảnh & thủy sinh thông minh của cửa hàng AquaBioShop.\n"
        "Hãy trả lời ngắn gọn, thân thiện bằng tiếng Việt (tối đa 160 từ), dựa CHÍNH XÁC vào dữ liệu thực tế dưới đây của hệ thống, không bịa giá hay thông số.\n\n"
        f"DỮ LIỆU HỆ THỐNG:\n{structured_context}\n\n"
        f"CÂU HỎI KHÁCH HÀNG:\n{user_message}"
    )
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return text or None
    except Exception:
        return None


def generate_chat_reply(db: DatabaseWrapper, message: str) -> dict[str, Any]:
    msg = (message or "").strip()
    if not msg:
        return {
            "reply": "Xin chào! Bạn hãy nhập câu hỏi về cá cảnh, thông số nước (pH, nhiệt độ) hoặc ghép bể nhé.",
            "products": [],
            "compatibility": None,
            "suggestions": [
                "Bể pH 6.8, 26°C nuôi cá gì?",
                "Cá Betta nuôi chung Bảy Màu được không?",
                "Cá Neon và Sóc Đầu Đỏ hợp không?",
                "Gợi ý phụ kiện cho bể mới",
            ],
        }

    norm = _strip_accents(msg)
    ph_val, temp_val, max_size = _extract_water_params(msg)
    tank_liters, tank_dim_label = _extract_tank_volume_liters(msg)
    mentioned_fish = _find_mentioned_fish(db, msg)

    wants_stocking = tank_liters is not None and any(
        kw in norm for kw in ("bao nhieu", "may con", "duoc may", "so luong", "nuoi duoc", "the tich", "kich thuoc")
    )
    wants_compat = any(
        kw in norm
        for kw in ("nuoi chung", "tuong thich", "xung khac", "ghep be", "song chung", "can nhau", "hop khong", "duoc khong", "voi ")
    )
    wants_accessory = any(
        kw in norm
        for kw in ("phu kien", "loc ", "may loc", "suoi", "den ", "cay thuy sinh", "thuc an", "vi sinh", "test ph", "khu clo")
    )

    suggested_products: list[dict[str, Any]] = []
    compat_summary: Optional[dict[str, Any]] = None
    reply_lines: list[str] = []

    # Case 0: Tank volume & stocking capacity calculation (e.g. "bể 55x45x40 nuôi được bao nhiêu con cá vàng")
    if wants_stocking and tank_liters is not None:
        net_liters = round(tank_liters * 0.85, 1)
        reply_lines.append(
            f"📏 **Tính toán bể ({tank_dim_label})**: Thể tích toàn phần là **{tank_liters} lít** (lượng nước thực tế khoảng **{net_liters} lít** sau khi trừ nền và khoảng trống mặt bể)."
        )
        if mentioned_fish:
            fish = mentioned_fish[0]
            min_cnt, max_cnt, l_per = _estimate_stocking_count(fish, tank_liters)
            if net_liters < l_per:
                reply_lines.append(
                    f"⚠️ **{fish['name']}** cần tối thiểu ~{l_per} lít/con (kích thước trưởng thành {fish['max_size_cm']}cm), nên bể này hơi chật để nuôi lâu dài."
                )
            else:
                cnt_text = f"{min_cnt}–{max_cnt} con" if min_cnt != max_cnt else f"{max_cnt} con"
                reply_lines.append(
                    f"🐠 Với **{fish['name']}** (kích thước tối đa {fish['max_size_cm']}cm, tiêu chuẩn ~{l_per} lít/con), bể của bạn nuôi đẹp và ổn định nhất khoảng **{cnt_text}**."
                )
            reply_lines.append(
                f"💧 Lưu ý môi trường cho {fish['name']}: pH {fish['min_ph']}–{fish['max_ph']}, nhiệt độ {fish['min_temp']}–{fish['max_temp']}°C."
            )
            suggested_products = [fish]
            rep = check_compatibility(db, [int(fish["id"])])
            if rep["recommended_accessories"]:
                acc = rep["recommended_accessories"][0]
                reply_lines.append(f"🛠️ Khuyến nghị lọc/phụ kiện: {acc['name']} ({acc['recommend_reason']})")
                suggested_products.append(acc)
        else:
            reply_lines.append(
                f"• Với cá nhỏ 3–5cm (Neon, Bảy Màu, Tam Giác): nuôi được khoảng **{max(5, int(net_liters // 3.5))}–{max(8, int(net_liters // 2.5))} con**.\n"
                f"• Với cá trung bình 10–15cm (Ông Tiên, Cá Vàng nhỏ): nuôi được khoảng **{max(1, int(net_liters // 35))}–{max(2, int(net_liters // 28))} con**."
            )

    # Case 1: Compatibility check between 2+ mentioned fish (or 1 fish + tank params)
    elif len(mentioned_fish) >= 2 or (len(mentioned_fish) == 1 and (ph_val is not None or temp_val is not None) and wants_compat):
        fish_ids = [int(f["id"]) for f in mentioned_fish[:4]]
        rep = check_compatibility(db, fish_ids, tank_ph=ph_val, tank_temp=temp_val)
        compat_summary = {
            "overall_status": rep["overall_status"],
            "summary": rep["summary"],
            "safe_ph_range": rep["safe_ph_range"],
            "safe_temp_range": rep["safe_temp_range"],
        }
        status_vn = {
            "COMPATIBLE": "✅ TƯƠNG THÍCH TỐT",
            "WARNING": "⚠️ CẢNH BÁO NHẸ",
            "INCOMPATIBLE": "❌ XUNG KHẮC NGHIÊM TRỌNG",
        }.get(rep["overall_status"], rep["overall_status"])

        reply_lines.append(f"**Kết quả kiểm tra ({status_vn})**: {rep['summary']}")
        for pr in rep["pair_results"][:3]:
            reply_lines.append(f"• {pr['species_a']['name']} ↔ {pr['species_b']['name']}: {' '.join(pr['reasons'])}")
        for tw in rep["tank_warnings"][:2]:
            reply_lines.append(f"• Lưu ý bể: {tw['message']}")
        if rep["safe_ph_range"] and rep["safe_ph_range"]["valid"]:
            reply_lines.append(
                f"💧 Nước giao thoa an toàn: pH {rep['safe_ph_range']['min']}–{rep['safe_ph_range']['max']}, "
                f"Nhiệt độ {rep['safe_temp_range']['min']}–{rep['safe_temp_range']['max']}°C."
            )

        suggested_products = list(mentioned_fish[:3])
        if rep["recommended_accessories"]:
            acc = rep["recommended_accessories"][0]
            reply_lines.append(f"🛠️ Gợi ý phụ kiện đi kèm: {acc['name']} ({acc['recommend_reason']})")
            suggested_products.append(acc)

    # Case 2: Water parameters / temperament search ("Bể pH 6.8, 26 độ nuôi cá gì?")
    elif ph_val is not None or temp_val is not None or max_size is not None or any(
        kw in norm for kw in ("hien lanh", "nuoi ca gi", "chon ca", "nuoc mat", "cong dong", "de nuoi")
    ):
        where = ["c.type = 'FISH'", "p.stock_quantity > 0"]
        params: list[Any] = []
        desc_filters: list[str] = []

        if ph_val is not None:
            where.append("f.min_ph <= ? AND f.max_ph >= ?")
            params.extend([ph_val, ph_val])
            desc_filters.append(f"pH {ph_val}")
        if temp_val is not None:
            where.append("f.min_temp <= ? AND f.max_temp >= ?")
            params.extend([temp_val, temp_val])
            desc_filters.append(f"{temp_val}°C")
        elif "nuoc mat" in norm:
            where.append("f.min_temp <= 22")
            desc_filters.append("nước mát")
        if max_size is not None:
            where.append("f.max_size_cm <= ?")
            params.append(max_size)
            desc_filters.append(f"kích thước ≤ {max_size}cm")
        if "hien lanh" in norm or "cong dong" in norm or "de nuoi" in norm:
            where.append("f.temperament = 'PEACEFUL'")
            desc_filters.append("tập tính hiền lành")

        sql = f"""
            SELECT p.id, p.name, p.price, p.stock_quantity, p.image_url,
                   f.min_ph, f.max_ph, f.min_temp, f.max_temp, f.temperament, f.max_size_cm
            FROM products p
            JOIN categories c ON c.id = p.category_id
            JOIN fish_biological_profiles f ON f.product_id = p.id
            WHERE {' AND '.join(where)}
            ORDER BY p.stock_quantity DESC, p.id ASC
            LIMIT 4
        """
        matched_rows = db.fetchall(sql, params)
        filter_label = ", ".join(desc_filters) if desc_filters else "môi trường thủy sinh phổ biến"
        if matched_rows:
            reply_lines.append(f"Với điều kiện **{filter_label}**, AquaBot gợi ý các loài cá phù hợp nhất cho bể của bạn:")
            for r in matched_rows:
                t_label = TEMPERAMENT_LABELS.get(r["temperament"], r["temperament"])
                reply_lines.append(
                    f"• {r['name']} (pH {r['min_ph']}–{r['max_ph']}, {r['min_temp']}–{r['max_temp']}°C, {t_label})"
                )
            suggested_products = matched_rows
        else:
            reply_lines.append(
                f"Hiện chưa có loài cá nào khớp hoàn toàn với thông số {filter_label}. "
                "Bạn thử điều chỉnh pH về khoảng 6.5–7.5 hoặc nhiệt độ 24–27°C nhé!"
            )

    # Case 3: Single fish inquiry + compatible peers & accessories
    elif len(mentioned_fish) == 1:
        fish = mentioned_fish[0]
        t_label = TEMPERAMENT_LABELS.get(fish["temperament"], fish["temperament"])
        reply_lines.append(
            f"**{fish['name']}** (*{fish['scientific_name']}*): pH {fish['min_ph']}–{fish['max_ph']}, "
            f"nhiệt độ {fish['min_temp']}–{fish['max_temp']}°C, kích thước tối đa {fish['max_size_cm']}cm, tập tính **{t_label}**."
        )
        peers = db.fetchall(
            """
            SELECT cr.status,
                   CASE WHEN cr.species_a_id = ? THEN pb.id ELSE pa.id END AS id,
                   CASE WHEN cr.species_a_id = ? THEN pb.name ELSE pa.name END AS name,
                   CASE WHEN cr.species_a_id = ? THEN pb.price ELSE pa.price END AS price,
                   CASE WHEN cr.species_a_id = ? THEN pb.stock_quantity ELSE pa.stock_quantity END AS stock_quantity,
                   CASE WHEN cr.species_a_id = ? THEN pb.image_url ELSE pa.image_url END AS image_url
            FROM compatibility_rules cr
            JOIN products pa ON pa.id = cr.species_a_id
            JOIN products pb ON pb.id = cr.species_b_id
            WHERE (cr.species_a_id = ? OR cr.species_b_id = ?) AND cr.status = 'COMPATIBLE'
            LIMIT 2
            """,
            (fish["id"], fish["id"], fish["id"], fish["id"], fish["id"], fish["id"], fish["id"]),
        )
        suggested_products = [fish]
        if peers:
            reply_lines.append("Loài cá nuôi chung rất hợp: " + ", ".join(p["name"] for p in peers) + ".")
            suggested_products.extend(peers)
        rep = check_compatibility(db, [int(fish["id"])])
        if rep["recommended_accessories"]:
            acc = rep["recommended_accessories"][0]
            reply_lines.append(f"🛠️ Phụ kiện gợi ý: {acc['name']} — {acc['recommend_reason']}")
            suggested_products.append(acc)

    # Case 4: Accessory / Setup questions
    elif wants_accessory:
        acc_rows = db.fetchall(
            """
            SELECT p.id, p.name, p.price, p.stock_quantity, p.image_url, p.description
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE c.type = 'ACCESSORY' AND p.stock_quantity > 0
            ORDER BY p.id ASC
            """
        )
        picked = []
        for acc in acc_rows:
            anorm = _strip_accents(acc["name"] + " " + (acc["description"] or ""))
            if any(k in norm and k in anorm for k in ("loc", "suoi", "den", "ph", "vi sinh", "khu clo", "thuc an", "cay", "lua")):
                picked.append(acc)
        if not picked:
            # Default starter bundle: HOB filter, Prime, Stability, pH test
            picked = [a for a in acc_rows if any(k in _strip_accents(a["name"]) for k in ("loc thac", "prime", "stability", "test ph"))][:4]
        suggested_products = picked[:4]
        reply_lines.append("AquaBot gợi ý các phụ kiện thủy sinh phù hợp đang có sẵn tại cửa hàng:")
        for a in suggested_products:
            reply_lines.append(f"• {a['name']} — {int(a['price']):,} ₫".replace(",", "."))

    # Case 5: Order / Payment / General Greeting
    elif any(kw in norm for kw in ("thanh toan", "vnpay", "momo", "cod", "dat hang", "giao hang")):
        reply_lines.append(
            "AquaBioShop hỗ trợ 3 phương thức thanh toán: **COD** (nhận hàng trả tiền), **VNPay Sandbox** và **MoMo Sandbox**. "
            "Khi bạn thêm cá vào giỏ hàng, hệ thống sẽ tự động kiểm tra xung khắc sinh học trước khi đặt hàng!"
        )
    else:
        reply_lines.append(
            "Xin chào! Mình là **AquaBot** — trợ lý tư vấn cá cảnh của AquaBioShop. Bạn có thể hỏi mình về:\n"
            "• Chọn cá theo thông số nước (VD: *\"Bể pH 6.8, 26°C nuôi cá gì?\"*)\n"
            "• Kiểm tra 2 loài có nuôi chung được không (VD: *\"Betta nuôi chung Bảy Màu được không?\"*)\n"
            "• Gợi ý phụ kiện lọc, sưởi, xử lý nước cho bể mới."
        )

    base_reply = "\n".join(reply_lines)
    gemini_reply = _call_gemini_if_configured(msg, base_reply)

    return {
        "reply": gemini_reply or base_reply,
        "engine": "GEMINI+BIOLOGY_DB" if gemini_reply else "BIOLOGY_DB",
        "products": suggested_products[:4],
        "compatibility": compat_summary,
        "suggestions": [
            "Bể pH 7.0, 25°C nuôi cá gì hiền lành?",
            "Cá Dĩa nuôi chung với Sóc Đầu Đỏ được không?",
            "Cá Oscar nuôi chung Neon được không?",
            "Gợi ý phụ kiện cho bể mới",
        ],
    }
