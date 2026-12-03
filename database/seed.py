import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend import config
from backend.db import get_db, init_schema
from backend.middleware.auth import hash_password

CATEGORIES = [
    ("Cá Thủy Sinh Đàn", "FISH"),
    ("Cá Betta & Labyrinth", "FISH"),
    ("Cá Dĩa & Cichlid", "FISH"),
    ("Cá Vàng & Cá Koi", "FISH"),
    ("Cá Rồng & Cá Săn Mồi", "FISH"),
    ("Cá Đáy & Tép Cảnh", "FISH"),
    ("Lọc & Sủi Oxy", "ACCESSORY"),
    ("Sưởi & Kiểm Soát Nhiệt", "ACCESSORY"),
    ("Đèn & Cây Thủy Sinh", "ACCESSORY"),
    ("Xử Lý Nước & Đo pH", "ACCESSORY"),
    ("Thức Ăn & Dinh Dưỡng", "ACCESSORY"),
    ("Lũa, Đá & Hang Trú Ẩn", "ACCESSORY"),
]

# 36 Ornamental Fish Species with full biological profiles
FISH_PRODUCTS = [
    # (cat_name, name, price, stock, img_slug, color1, color2, desc, sci, min_ph, max_ph, min_temp, max_temp, temperament, max_size_cm)
    ("Cá Thủy Sinh Đàn", "Cá Neon Tetra (Paracheirodon innesi)", 15000, 180, "fish-neon-tetra", "#00b4d8", "#ef233c",
     "Loài cá đàn nổi tiếng với dải màu xanh dạ quang và đỏ rực, bơi theo đàn rất đẹp trong bể thủy sinh.",
     "Paracheirodon innesi", 6.0, 7.2, 21.0, 26.0, "PEACEFUL", 4),
    ("Cá Thủy Sinh Đàn", "Cá Neon Vua (Cardinal Tetra)", 28000, 120, "fish-cardinal-tetra", "#0077b6", "#d90429",
     "Dải màu đỏ chạy dọc toàn thân kết hợp ánh xanh lam rực rỡ, ưa nước hơi axit và bể nhiều cây.",
     "Paracheirodon axelrodi", 5.5, 7.0, 23.0, 28.0, "PEACEFUL", 5),
    ("Cá Thủy Sinh Đàn", "Cá Bảy Màu Full Red (Guppy)", 45000, 95, "fish-guppy-red", "#e63946", "#ffb703",
     "Dòng Guppy thuần chủng đuôi xòe đỏ rực, dễ nuôi, sinh sản tốt trong nước trung tính.",
     "Poecilia reticulata", 6.8, 7.8, 22.0, 28.0, "PEACEFUL", 5),
    ("Cá Thủy Sinh Đàn", "Cá Mún Đỏ (Red Platy)", 20000, 110, "fish-platy", "#f77f00", "#d62828",
     "Cá hiền lành, màu cam đỏ bắt mắt, khỏe mạnh và phù hợp cho người mới chơi thủy sinh.",
     "Xiphophorus maculatus", 7.0, 8.0, 21.0, 27.0, "PEACEFUL", 6),
    ("Cá Thủy Sinh Đàn", "Cá Trân Châu Đen (Black Molly)", 22000, 85, "fish-molly", "#2b2d42", "#8d99ae",
     "Thân đen tuyền sang trọng, hỗ trợ rỉa rêu tóc nhẹ trong bể cộng đồng.",
     "Poecilia sphenops", 7.0, 8.2, 23.0, 28.0, "PEACEFUL", 8),
    ("Cá Thủy Sinh Đàn", "Cá Đuôi Kiếm Đỏ (Swordtail)", 30000, 70, "fish-swordtail", "#fb5607", "#ffbe0b",
     "Con trống có phần đuôi kéo dài như thanh kiếm, bơi lội linh hoạt tầng giữa và tầng mặt.",
     "Xiphophorus hellerii", 7.0, 8.0, 21.0, 27.0, "PEACEFUL", 12),
    ("Cá Thủy Sinh Đàn", "Cá Tam Giác (Harlequin Rasbora)", 22000, 130, "fish-rasbora", "#f4a261", "#264653",
     "Mảng tam giác đen nổi bật trên nền đồng ánh hồng, cực kỳ hiền lành và thích bơi đàn.",
     "Trigonostigma heteromorpha", 6.0, 7.5, 22.0, 27.0, "PEACEFUL", 5),
    ("Cá Thủy Sinh Đàn", "Cá Sóc Đầu Đỏ (Rummy Nose Tetra)", 32000, 105, "fish-rummynose", "#d90429", "#edf2f4",
     "Đầu đỏ rực và đuôi kẻ sọc đen trắng, bơi đàn đồng đều nhất trong các dòng Tetra.",
     "Hemigrammus rhodostomus", 5.8, 7.0, 24.0, 29.0, "PEACEFUL", 5),
    ("Cá Thủy Sinh Đàn", "Cá Ngựa Vằn (Zebra Danio)", 15000, 150, "fish-danio", "#457b9d", "#f1faee",
     "Bơi nhanh khỏe, sọc ngang xanh bạc, chịu được biên độ nhiệt rộng.",
     "Danio rerio", 6.5, 7.5, 18.0, 25.0, "PEACEFUL", 5),
    ("Cá Thủy Sinh Đàn", "Cá Tứ Vân (Tiger Barb)", 25000, 65, "fish-tiger-barb", "#f77f00", "#1d3557",
     "Sọc đen vằn cam nổi bật, hiếu động, hay rỉa vây các loài cá bơi chậm nếu nuôi ít con.",
     "Puntigrus tetrazona", 6.2, 7.5, 22.0, 27.0, "SEMI_AGGRESSIVE", 7),
    ("Cá Thủy Sinh Đàn", "Cá Anh Đào (Cherry Barb)", 24000, 90, "fish-cherry-barb", "#c9184a", "#ff758f",
     "Cá trống lên màu đỏ anh đào rực rỡ, hiền lành hơn hẳn Tứ Vân, hợp bể thủy sinh rậm rạp.",
     "Puntius titteya", 6.0, 7.5, 22.0, 27.0, "PEACEFUL", 5),
    ("Cá Thủy Sinh Đàn", "Cá Hồng Nhung (Serpae Tetra)", 26000, 75, "fish-serpae", "#ba181b", "#161a1d",
     "Thân đỏ thẫm chấm đen gần mang, năng động và có thể rỉa vây cá vây dài.",
     "Hyphessobrycon eques", 6.0, 7.5, 22.0, 27.0, "SEMI_AGGRESSIVE", 5),

    ("Cá Betta & Labyrinth", "Cá Betta Halfmoon Xanh Đen", 120000, 28, "fish-betta-hm", "#1d3557", "#00b4d8",
     "Vây đuôi xòe tròn 180 độ uyển chuyển, thích hợp nuôi riêng hoặc ghép cẩn trọng với cá tầng đáy hiền.",
     "Betta splendens", 6.5, 7.5, 24.0, 29.0, "SEMI_AGGRESSIVE", 7),
    ("Cá Betta & Labyrinth", "Cá Betta Koi Galaxy", 185000, 14, "fish-betta-koi", "#e63946", "#ffd166",
     "Vảy ánh kim loại đa sắc đỏ-trắng-đen-xanh độc đáo, mỗi cá thể mang hoa văn riêng biệt.",
     "Betta splendens var.", 6.5, 7.5, 24.0, 29.0, "SEMI_AGGRESSIVE", 7),
    ("Cá Betta & Labyrinth", "Cá Tai Tượng Đuôi Xanh (Dwarf Gourami)", 55000, 42, "fish-dwarf-gourami", "#0096c7", "#fb5607",
     "Sọc lam cam ánh kim sang trọng, thở khí trời qua cơ quan mê lộ, thích bể nhiều cây.",
     "Trichogaster lalius", 6.2, 7.5, 24.0, 28.0, "PEACEFUL", 8),
    ("Cá Betta & Labyrinth", "Cá Sặc Gấm Trân Châu (Pearl Gourami)", 65000, 36, "fish-pearl-gourami", "#b5838d", "#ffb4a2",
     "Hoa văn đốm ngọc trai thanh lịch, tính cách điềm đạm phù hợp bể thủy sinh trung bình - lớn.",
     "Trichopodus leerii", 6.0, 7.5, 24.0, 29.0, "PEACEFUL", 12),
    ("Cá Betta & Labyrinth", "Cá Thiên Đường (Paradise Fish)", 45000, 40, "fish-paradise", "#3a86ff", "#ff006e",
     "Khỏe mạnh, chịu lạnh tốt nhưng có tính lãnh thổ với cá nhỏ và cá vây dài.",
     "Macropodus opercularis", 6.2, 7.8, 18.0, 26.0, "SEMI_AGGRESSIVE", 10),

    ("Cá Dĩa & Cichlid", "Cá Dĩa Blue Diamond (Discus)", 420000, 12, "fish-discus-blue", "#0077b6", "#48cae4",
     "Nữ hoàng cá cảnh với dáng tròn dẹt xanh lam ngọc, ưa nước ấm sạch và pH hơi axit.",
     "Symphysodon aequifasciatus", 5.8, 6.8, 27.0, 31.0, "PEACEFUL", 18),
    ("Cá Dĩa & Cichlid", "Cá Dĩa Đỏ Pigeon Blood", 460000, 10, "fish-discus-red", "#e63946", "#ffb703",
     "Màu cam đỏ rực điểm vân trắng, yêu cầu lọc tốt và nhiệt độ ổn định 28–30°C.",
     "Symphysodon aequifasciatus", 5.8, 6.8, 27.0, 31.0, "PEACEFUL", 18),
    ("Cá Dĩa & Cichlid", "Cá Ông Tiên Ba Đuôi (Angelfish)", 75000, 48, "fish-angelfish", "#adb5bd", "#212529",
     "Dáng bơi uy nghi với vây lưng và vây hậu môn dài, dễ săn cá quá nhỏ khi trưởng thành.",
     "Pterophyllum scalare", 6.2, 7.4, 24.0, 29.0, "SEMI_AGGRESSIVE", 15),
    ("Cá Dĩa & Cichlid", "Cá Phượng Hoàng Lam (German Blue Ram)", 95000, 32, "fish-ram-cichlid", "#4cc9f0", "#f72585",
     "Dòng Cichlid lùn rực rỡ nhất cho bể thủy sinh nước ấm, khá hiền trừ lúc sinh sản.",
     "Mikrogeophagus ramirezi", 5.8, 7.0, 26.0, 30.0, "PEACEFUL", 6),
    ("Cá Dĩa & Cichlid", "Cá Ali Vàng (Electric Yellow Lab)", 68000, 38, "fish-yellow-lab", "#ffd60a", "#1d1e22",
     "Cichlid hồ Malawi màu vàng chanh rực, ưa nước kiềm pH cao và xếp đá nhiều hang.",
     "Labidochromis caeruleus", 7.6, 8.6, 24.0, 28.0, "SEMI_AGGRESSIVE", 12),
    ("Cá Dĩa & Cichlid", "Cá Tai Tượng Châu Phi (Oscar)", 190000, 18, "fish-oscar", "#d90429", "#2b2d42",
     "Cá thông minh nhận diện được chủ, kích thước lớn và ăn tạp, sẽ ăn các loài cá nhỏ.",
     "Astronotus ocellatus", 6.5, 7.5, 24.0, 28.0, "AGGRESSIVE", 35),
    ("Cá Dĩa & Cichlid", "Cá La Hán Thái Đỏ (Flowerhorn)", 650000, 8, "fish-flowerhorn", "#e01e37", "#ffba08",
     "Đầu gù phong thủy và vảy châu lấp lánh, tính cách cực kỳ hung dữ, thường nuôi đơn.",
     "Cichlasoma hybrid", 7.0, 7.8, 26.0, 30.0, "AGGRESSIVE", 30),

    ("Cá Vàng & Cá Koi", "Cá Vàng Oranda Đầu Lân Đỏ Trắng", 145000, 24, "fish-oranda", "#ef233c", "#f8f9fa",
     "Bướu đầu phát triển đẹp, thân tròn bơi chậm, ưa nước mát giàu oxy và không nuôi chung cá rỉa vây.",
     "Carassius auratus", 6.8, 7.8, 16.0, 23.0, "PEACEFUL", 18),
    ("Cá Vàng & Cá Koi", "Cá Vàng Ranchu Nhật", 210000, 15, "fish-ranchu", "#fb8500", "#ffffff",
     "Dáng lưng cong không vây lưng đáng yêu, thích hợp bể rộng nước mát sạch.",
     "Carassius auratus var.", 6.8, 7.8, 16.0, 23.0, "PEACEFUL", 15),
    ("Cá Vàng & Cá Koi", "Cá Koi Kohaku Nhật (Size 18cm)", 320000, 14, "fish-koi-kohaku", "#d90429", "#ffffff",
     "Hoa văn đỏ trắng cổ điển, thích hợp hồ non bộ ngoài trời hoặc bể kính lớn nước mát.",
     "Cyprinus rubrofuscus", 6.8, 7.8, 15.0, 24.0, "PEACEFUL", 65),
    ("Cá Vàng & Cá Koi", "Cá Koi Bướm Vây Dài", 260000, 19, "fish-butterfly-koi", "#ffb703", "#f1faee",
     "Bộ vây mềm mại thướt tha như dải lụa dưới nước, khỏe mạnh và ăn tạp.",
     "Cyprinus rubrofuscus var.", 6.8, 7.8, 15.0, 24.0, "PEACEFUL", 55),

    ("Cá Rồng & Cá Săn Mồi", "Cá Ngân Long (Silver Arowana)", 850000, 6, "fish-arowana", "#adb5bd", "#e9ecef",
     "Dáng bơi vương giả tầng mặt, cần bể dài tối thiểu 1m5, ăn cá mồi và tép.",
     "Osteoglossum bicirrhosum", 6.2, 7.2, 24.0, 29.0, "AGGRESSIVE", 80),
    ("Cá Rồng & Cá Săn Mồi", "Cá Bạch Ngọc Phi Thuyền (Bala Shark)", 95000, 26, "fish-bala-shark", "#8d99ae", "#2b2d42",
     "Thân thon bạc vây viền đen giống cá mập, bơi rất nhanh, cần bể rộng.",
     "Balantiocheilos melanopterus", 6.5, 7.5, 22.0, 28.0, "PEACEFUL", 30),
    ("Cá Rồng & Cá Săn Mồi", "Cá Bướm Châu Phi (African Butterfly)", 180000, 11, "fish-butterfly", "#6c584c", "#dda15e",
     "Chuyên sống sát mặt nước với bộ vây ngực lớn như cánh bướm, có thể săn cá rất nhỏ tầng mặt.",
     "Pantodon buchholzi", 6.2, 7.2, 24.0, 28.0, "SEMI_AGGRESSIVE", 12),

    ("Cá Đáy & Tép Cảnh", "Cá Chuột Panda (Panda Corydoras)", 42000, 64, "fish-cory-panda", "#f8f9fa", "#212529",
     "Cá dọn đáy hiền lành đáng yêu với đốm đen quanh mắt, thích nền cát mịn và sống theo nhóm.",
     "Corydoras panda", 6.2, 7.4, 21.0, 26.0, "PEACEFUL", 5),
    ("Cá Đáy & Tép Cảnh", "Cá Otocinclus (Ốc Tiêu Rỉa Rêu)", 48000, 52, "fish-otocinclus", "#8d99ae", "#e9ecef",
     "Chuyên gia ăn rêu nâu và rêu hại trên lá cây thủy sinh, cực kỳ hiền lành.",
     "Otocinclus vittatus", 6.2, 7.4, 22.0, 26.0, "PEACEFUL", 4),
    ("Cá Đáy & Tép Cảnh", "Cá Tỳ Bà Lùn Bristlenose (Pleco)", 85000, 30, "fish-pleco", "#582f0e", "#a68a64",
     "Kích thước nhỏ gọn giúp lau kính và lũa hiệu quả mà không phá cây thủy sinh.",
     "Ancistrus cirrhosus", 6.5, 7.6, 22.0, 27.0, "PEACEFUL", 12),
    ("Cá Đáy & Tép Cảnh", "Tép Đỏ Fire Red (Red Cherry Shrimp)", 18000, 220, "fish-cherry-shrimp", "#d90429", "#ff758f",
     "Tép cảnh màu đỏ tươi giúp dọn thức ăn thừa và rêu, dễ làm mồi cho cá lớn hoặc cá hung dữ.",
     "Neocaridina davidi", 6.5, 7.6, 20.0, 26.0, "PEACEFUL", 3),
    ("Cá Đáy & Tép Cảnh", "Cá Heo Hề (Clown Loach)", 135000, 22, "fish-clown-loach", "#fb5607", "#212529",
     "Sọc cam đen rực rỡ, chuyên ăn ốc hại ở tầng đáy, ưa bể ấm và nhiều khe trú ẩn.",
     "Chromobotia macracanthus", 6.2, 7.4, 25.0, 29.0, "PEACEFUL", 25),
]

# 20 Aquatic Accessories
ACCESSORY_PRODUCTS = [
    ("Lọc & Sủi Oxy", "Lọc Thùng Atman DF-700 (820L/h)", 790000, 22, "acc-canister-filter", "#023e8a", "#90e0ef",
     "Lọc thùng đa tầng công suất mạnh, phù hợp bể 80–200 lít và các dòng cá lớn nhiều chất thải."),
    ("Lọc & Sủi Oxy", "Lọc Thác Treo Thành Bể Sunsun HBL-801", 230000, 45, "acc-hob-filter", "#0077b6", "#caf0f8",
     "Thiết kế mỏng gọn chạy êm, dòng chảy dịu phù hợp bể thủy sinh nhỏ nuôi Neon, Guppy, Betta."),
    ("Lọc & Sủi Oxy", "Máy Sủi Oxy Siêu Êm Gex e-Air 2000", 165000, 50, "acc-air-pump", "#0096c7", "#ade8f4",
     "Tăng cường oxy hòa tan ổn định cho bể cá vàng, cá Koi hoặc bể mật độ cao."),
    ("Lọc & Sủi Oxy", "Vật Liệu Lọc Sứ Bi & Matrix (Túi 1L)", 120000, 80, "acc-bio-media", "#6c757d", "#dee2e6",
     "Đá lọc sinh học xốp siêu nhẹ giúp vi sinh hiếu khí trú ngụ, giữ nước trong vắt."),

    ("Sưởi & Kiểm Soát Nhiệt", "Thanh Sưởi Thủy Sinh Eheim Thermocontrol 100W", 450000, 30, "acc-heater-100w", "#d90429", "#ffd166",
     "Sưởi tự ngắt chính xác 18–34°C, giữ ổn định nhiệt độ cho Cá Dĩa, Ram, Neon, Betta vào mùa lạnh."),
    ("Sưởi & Kiểm Soát Nhiệt", "Sưởi Inox Chống Vỡ Periha 200W", 240000, 35, "acc-heater-200w", "#e63946", "#adb5bd",
     "Vỏ inox chống va đập an toàn khi nuôi các loài cá lớn như Oscar, La Hán, Cá Rồng."),
    ("Sưởi & Kiểm Soát Nhiệt", "Quạt Làm Mát Bể Cá Gex Aqua Cool Fan", 290000, 25, "acc-cooling-fan", "#48cae4", "#023e8a",
     "Hạ nhiệt nước bể 2–4°C cho cá vàng Oranda, Ranchu, Cá Koi và tép cảnh vào mùa hè."),
    ("Sưởi & Kiểm Soát Nhiệt", "Nhiệt Kế Điện Tử Dán Kính Bể Cá", 65000, 90, "acc-thermometer", "#2b2d42", "#06d6a0",
     "Hiển thị nhiệt độ chính xác ±0.1°C giúp người nuôi theo dõi môi trường liên tục."),

    ("Đèn & Cây Thủy Sinh", "Đèn LED WRGB Chihiros AII 60cm", 980000, 18, "acc-led-wrgb", "#3a86ff", "#ff006e",
     "Quang phổ WRGB kích thích màu sắc rực rỡ cho cá Neon, Cá Dĩa và giúp cây thủy sinh quang hợp."),
    ("Đèn & Cây Thủy Sinh", "Cây Thủy Sinh Dương Xỉ Java (Bụi Lớn)", 65000, 70, "acc-java-fern", "#2d6a4f", "#74c69d",
     "Cây thủy sinh dễ sống không cần CO2, tạo bóng râm và chỗ ẩn nấp tự nhiên cho cá."),
    ("Đèn & Cây Thủy Sinh", "Cây Ráy Nana Buộc Lũa Mini", 95000, 55, "acc-anubias", "#1b4332", "#52b788",
     "Lá dày khỏe, không bị cá ăn tạp phá hại, phù hợp cả bể Cichlid và bể cá cộng đồng."),
    ("Đèn & Cây Thủy Sinh", "Rêu Java & Cỏ Thìa Nền Thủy Sinh", 45000, 85, "acc-java-moss", "#40916c", "#95d5b2",
     "Nơi trú ẩn lý tưởng cho Tép Red Cherry và cá bột tránh bị cá lớn săn bắt."),

    ("Xử Lý Nước & Đo pH", "Bộ Test pH Nước Ngọt Sera (Đo 100 Lần)", 215000, 48, "acc-ph-test", "#7209b7", "#4cc9f0",
     "Bộ thuốc thử kiểm tra nhanh độ pH từ 4.5 đến 9.0 giúp đảm bảo vùng nước giao thoa an toàn."),
    ("Xử Lý Nước & Đo pH", "Dung Dịch Khử Clo & Kim Loại Nặng Seachem Prime 250ml", 260000, 60, "acc-prime", "#0077b6", "#f72585",
     "Khử tức thì Clo, Chloramine và giải độc Amoniac khi thay nước hoặc thả cá mới."),
    ("Xử Lý Nước & Đo pH", "Vi Sinh Làm Trong Nước Stability 250ml", 240000, 55, "acc-stability", "#06d6a0", "#118ab2",
     "Thiết lập hệ vi sinh nitrat hóa nhanh chóng, ngăn ngừa sốc nước cho cá mới nhập bể."),
    ("Xử Lý Nước & Đo pH", "Bột Khoáng & Đệm pH 6.5 (Acid Buffer 300g)", 195000, 32, "acc-ph-buffer", "#560bad", "#b5179e",
     "Điều chỉnh và giữ ổn định độ pH 6.0–6.8 cho bể Cá Dĩa, Cardinal Tetra, Tép."),

    ("Thức Ăn & Dinh Dưỡng", "Thức Ăn Hạt Nhỏ Hikari Micro Pellets (45g)", 115000, 95, "acc-food-micro", "#f77f00", "#fcbf49",
     "Hạt siêu mịn chìm chậm giàu đạm cho Neon, Rasbora, Bảy Màu, Cá Anh Đào."),
    ("Thức Ăn & Dinh Dưỡng", "Thức Ăn Cá Dĩa & Cá Tầng Giữa Tetra Bits (300ml)", 175000, 65, "acc-food-bits", "#d62828", "#f77f00",
     "Tăng cường sắc tố đỏ tự nhiên, hỗ trợ tiêu hóa tốt cho Cá Dĩa, Ông Tiên, Cichlid."),

    ("Lũa, Đá & Hang Trú Ẩn", "Lũa Linh Sam Tạo Hình Hang Trú Ẩn (35cm)", 180000, 28, "acc-driftwood", "#7f4f24", "#b08968",
     "Chia cắt tầm nhìn và tạo lãnh thổ riêng, giảm xung đột cho cá bán hung dữ và cá đáy."),
    ("Lũa, Đá & Hang Trú Ẩn", "Bộ Đá Tai Mèo Xếp Hang Cichlid (5kg)", 150000, 34, "acc-cichlid-rock", "#495057", "#adb5bd",
     "Tạo hốc đá trú ẩn và hỗ trợ ổn định độ kiềm tự nhiên cho Ali Vàng và Pleco."),
]


def _generate_product_svg(slug: str, title: str, color1: str, color2: str, is_fish: bool) -> str:
    img_dir = config.FRONTEND_DIR / "assets" / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    file_path = img_dir / f"{slug}.svg"

    short_label = title.split("(")[0].strip()[:22]
    if is_fish:
        artwork = f"""
  <g transform="translate(180,108)">
    <ellipse cx="0" cy="0" rx="68" ry="34" fill="url(#g1)" opacity="0.96"/>
    <path d="M56,0 L102,-32 L88,0 L102,32 Z" fill="{color2}" opacity="0.92"/>
    <path d="M-12,-31 Q12,-58 34,-26 Z" fill="{color2}" opacity="0.85"/>
    <path d="M-8,30 Q14,50 28,27 Z" fill="{color2}" opacity="0.8"/>
    <path d="M-24,-6 Q-12,0 -24,6" stroke="#ffffff" stroke-width="3" fill="none" opacity="0.7"/>
    <circle cx="-42" cy="-7" r="6" fill="#ffffff"/>
    <circle cx="-43" cy="-7" r="3" fill="#0b132b"/>
    <circle cx="95" cy="-42" r="5" fill="#ffffff" opacity="0.45"/>
    <circle cx="108" cy="-58" r="3.5" fill="#ffffff" opacity="0.35"/>
    <circle cx="88" cy="-64" r="2.5" fill="#ffffff" opacity="0.3"/>
  </g>"""
    else:
        artwork = f"""
  <g transform="translate(180,108)">
    <rect x="-46" y="-44" width="92" height="88" rx="18" fill="url(#g1)" opacity="0.95"/>
    <rect x="-32" y="-28" width="64" height="22" rx="6" fill="#ffffff" opacity="0.28"/>
    <circle cx="0" cy="14" r="16" fill="{color2}" opacity="0.88"/>
    <path d="M-10,14 L10,14 M0,4 L0,24" stroke="#ffffff" stroke-width="4" stroke-linecap="round"/>
  </g>"""

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#071e3d"/>
      <stop offset="100%" stop-color="#113f67"/>
    </linearGradient>
    <linearGradient id="g1" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{color1}"/>
      <stop offset="100%" stop-color="{color2}"/>
    </linearGradient>
  </defs>
  <rect width="360" height="220" rx="16" fill="url(#bg)"/>
  <circle cx="52" cy="40" r="60" fill="{color1}" opacity="0.12"/>
  <circle cx="315" cy="185" r="70" fill="{color2}" opacity="0.12"/>
  <path d="M0,185 Q90,170 180,185 T360,185 L360,220 L0,220 Z" fill="#0b2545" opacity="0.7"/>
  {artwork}
  <text x="180" y="202" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="600" fill="#e0f2fe">{short_label}</text>
</svg>"""
    file_path.write_text(svg, encoding="utf-8")
    return f"/assets/images/{slug}.svg"


def _build_compatibility_rules(fish_ids: dict[str, int]) -> list[tuple[int, int, str, str]]:
    """Generate 120+ deterministic compatibility rules covering real aquatic scenarios."""
    rules: list[tuple[int, int, str, str]] = []
    seen: set[tuple[int, int]] = set()

    def add_rule(name_a: str, name_b: str, status: str, reason: str) -> None:
        id_a = fish_ids.get(name_a)
        id_b = fish_ids.get(name_b)
        if not id_a or not id_b or id_a == id_b:
            return
        pair = (min(id_a, id_b), max(id_a, id_b))
        if pair in seen:
            return
        seen.add(pair)
        rules.append((pair[0], pair[1], status, reason))

    peaceful_community = [
        "Cá Neon Tetra (Paracheirodon innesi)",
        "Cá Neon Vua (Cardinal Tetra)",
        "Cá Tam Giác (Harlequin Rasbora)",
        "Cá Sóc Đầu Đỏ (Rummy Nose Tetra)",
        "Cá Anh Đào (Cherry Barb)",
        "Cá Chuột Panda (Panda Corydoras)",
        "Cá Otocinclus (Ốc Tiêu Rỉa Rêu)",
        "Cá Tỳ Bà Lùn Bristlenose (Pleco)",
        "Cá Tai Tượng Đuôi Xanh (Dwarf Gourami)",
        "Cá Sặc Gấm Trân Châu (Pearl Gourami)",
        "Cá Phượng Hoàng Lam (German Blue Ram)",
    ]
    for i in range(len(peaceful_community)):
        for j in range(i + 1, len(peaceful_community)):
            add_rule(
                peaceful_community[i],
                peaceful_community[j],
                "COMPATIBLE",
                "Đều là loài hiền lành, sống tầng nước bổ trợ nhau và có dải pH/nhiệt độ giao thoa ổn định.",
            )

    livebearers = [
        "Cá Bảy Màu Full Red (Guppy)",
        "Cá Mún Đỏ (Red Platy)",
        "Cá Trân Châu Đen (Black Molly)",
        "Cá Đuôi Kiếm Đỏ (Swordtail)",
    ]
    for i in range(len(livebearers)):
        for j in range(i + 1, len(livebearers)):
            add_rule(
                livebearers[i],
                livebearers[j],
                "COMPATIBLE",
                "Nhóm cá đẻ con cùng ưa pH trung tính–hơi kiềm (7.0–7.8) và tính cách hòa đồng.",
            )
    for lb in livebearers:
        add_rule(lb, "Cá Chuột Panda (Panda Corydoras)", "COMPATIBLE", "Cá chuột tầng đáy hiền lành, chung sống hòa bình với cá đẻ con.")
        add_rule(lb, "Cá Otocinclus (Ốc Tiêu Rỉa Rêu)", "COMPATIBLE", "Giúp dọn rêu hại hiệu quả mà không làm phiền đàn cá.")
        add_rule(lb, "Cá Betta Halfmoon Xanh Đen", "INCOMPATIBLE", "Betta thường nhầm đuôi sặc sỡ của cá Bảy Màu/Đuôi Kiếm là đối thủ và tấn công rách vây.")
        add_rule(lb, "Cá Betta Koi Galaxy", "INCOMPATIBLE", "Cá Betta có xu hướng cắn rách vây các dòng cá đẻ con màu sắc sặc sỡ.")

    predators = [
        "Cá Tai Tượng Châu Phi (Oscar)",
        "Cá La Hán Thái Đỏ (Flowerhorn)",
        "Cá Ngân Long (Silver Arowana)",
    ]
    small_prey = [
        "Cá Neon Tetra (Paracheirodon innesi)",
        "Cá Neon Vua (Cardinal Tetra)",
        "Cá Bảy Màu Full Red (Guppy)",
        "Cá Tam Giác (Harlequin Rasbora)",
        "Cá Sóc Đầu Đỏ (Rummy Nose Tetra)",
        "Tép Đỏ Fire Red (Red Cherry Shrimp)",
        "Cá Chuột Panda (Panda Corydoras)",
        "Cá Otocinclus (Ốc Tiêu Rỉa Rêu)",
        "Cá Ngựa Vằn (Zebra Danio)",
    ]
    for pred in predators:
        for prey in small_prey:
            add_rule(
                pred,
                prey,
                "INCOMPATIBLE",
                "Kích thước chênh lệch quá lớn và tập tính săn mồi: cá lớn sẽ nuốt hoặc tấn công cá nhỏ/tép.",
            )

    cold_water = [
        "Cá Vàng Oranda Đầu Lân Đỏ Trắng",
        "Cá Vàng Ranchu Nhật",
        "Cá Koi Kohaku Nhật (Size 18cm)",
        "Cá Koi Bướm Vây Dài",
    ]
    warm_water = [
        "Cá Dĩa Blue Diamond (Discus)",
        "Cá Dĩa Đỏ Pigeon Blood",
        "Cá Neon Vua (Cardinal Tetra)",
        "Cá Phượng Hoàng Lam (German Blue Ram)",
        "Cá Betta Halfmoon Xanh Đen",
        "Cá Heo Hề (Clown Loach)",
    ]
    for cw in cold_water:
        for ww in warm_water:
            add_rule(
                cw,
                ww,
                "INCOMPATIBLE",
                "Xung khắc nhiệt độ nước: Cá Vàng/Koi sống nước mát (15–23°C) trong khi nhóm cá nhiệt đới cần 26–30°C.",
            )
        add_rule(cw, "Cá Tứ Vân (Tiger Barb)", "INCOMPATIBLE", "Cá Tứ Vân rất hay rỉa vây và đuôi dài bơi chậm của Cá Vàng/Koi Bướm.")

    # Specific warning & nuanced rules
    add_rule("Cá Ông Tiên Ba Đuôi (Angelfish)", "Cá Neon Tetra (Paracheirodon innesi)", "WARNING",
             "Cá Ông Tiên trưởng thành có thể săn Neon nhỏ trừ khi được nuôi chung từ nhỏ trong bể rộng nhiều cây.")
    add_rule("Cá Ông Tiên Ba Đuôi (Angelfish)", "Cá Tứ Vân (Tiger Barb)", "INCOMPATIBLE",
             "Cá Tứ Vân thường xuyên rỉa vây dài của Cá Ông Tiên gây stress và nhiễm trùng.")
    add_rule("Cá Ông Tiên Ba Đuôi (Angelfish)", "Cá Dĩa Blue Diamond (Discus)", "WARNING",
             "Có thể nuôi chung trong bể lớn trên 300L, nhưng Cá Ông Tiên tranh mồi nhanh hơn Cá Dĩa.")
    add_rule("Cá Dĩa Blue Diamond (Discus)", "Cá Sóc Đầu Đỏ (Rummy Nose Tetra)", "COMPATIBLE",
             "Cặp đôi kinh điển của bể thủy sinh Amazon nước ấm pH 6.0–6.8, rất hợp môi trường.")
    add_rule("Cá Dĩa Đỏ Pigeon Blood", "Cá Neon Vua (Cardinal Tetra)", "COMPATIBLE",
             "Cùng chịu được nhiệt độ 28–30°C và nước mềm hơi axit, tạo bố cục rừng Amazon tuyệt đẹp.")
    add_rule("Cá Dĩa Blue Diamond (Discus)", "Cá Ali Vàng (Electric Yellow Lab)", "INCOMPATIBLE",
             "Xung khắc pH và tập tính: Cá Dĩa cần pH axit (5.8–6.8) và yên tĩnh, Ali Vàng cần pH kiềm (7.6–8.6) và khá hung dữ.")
    add_rule("Cá Ali Vàng (Electric Yellow Lab)", "Tép Đỏ Fire Red (Red Cherry Shrimp)", "INCOMPATIBLE",
             "Ali Vàng sẽ săn và ăn sạch tép cảnh trong bể.")
    add_rule("Cá Betta Halfmoon Xanh Đen", "Cá Betta Koi Galaxy", "INCOMPATIBLE",
             "Không nuôi 2 cá Betta chung bể vì chúng sẽ đá nhau quyết liệt tranh lãnh thổ.")
    add_rule("Cá Betta Halfmoon Xanh Đen", "Cá Chuột Panda (Panda Corydoras)", "WARNING",
             "Có thể nuôi chung trong bể >= 40L có cây thủy sinh, nhưng cần theo dõi tính khí của từng cá thể Betta.")
    add_rule("Cá Betta Halfmoon Xanh Đen", "Tép Đỏ Fire Red (Red Cherry Shrimp)", "WARNING",
             "Một số cá Betta sẽ săn tép nhỏ; cần trồng rêu dày để tép ẩn nấp.")
    add_rule("Cá Hồng Nhung (Serpae Tetra)", "Cá Ông Tiên Ba Đuôi (Angelfish)", "INCOMPATIBLE",
             "Cá Hồng Nhung có xu hướng rỉa vây các loài cá vây dài như Ông Tiên và Betta.")
    add_rule("Cá Tứ Vân (Tiger Barb)", "Cá Hồng Nhung (Serpae Tetra)", "WARNING",
             "Đều là cá năng động hơi dữ, nên nuôi mỗi loài theo đàn >= 6 con để giảm cắn vây.")
    add_rule("Cá La Hán Thái Đỏ (Flowerhorn)", "Cá Tai Tượng Châu Phi (Oscar)", "INCOMPATIBLE",
             "Hai loài cá săn mồi hung dữ cao độ, dễ đánh nhau gây thương tích nặng trừ bể cực lớn có vách ngăn.")
    add_rule("Cá Bạch Ngọc Phi Thuyền (Bala Shark)", "Cá Chuột Panda (Panda Corydoras)", "COMPATIBLE",
             "Bala Shark tuy lớn nhưng tính hiền, sống tầng giữa–đáy hòa bình nếu bể đủ rộng.")
    add_rule("Cá Heo Hề (Clown Loach)", "Cá Sặc Gấm Trân Châu (Pearl Gourami)", "COMPATIBLE",
             "Cùng ưa nước ấm trung tính hơi axit và sống tầng nước khác nhau.")
    add_rule("Cá Thiên Đường (Paradise Fish)", "Cá Bảy Màu Full Red (Guppy)", "INCOMPATIBLE",
             "Cá Thiên Đường hay rượt đuổi và cắn đuôi các loài cá nhỏ màu sắc rực rỡ.")
    add_rule("Cá Bướm Châu Phi (African Butterfly)", "Tép Đỏ Fire Red (Red Cherry Shrimp)", "WARNING",
             "Cá Bướm sống sát mặt nước nhưng có thể đớp tép nếu tép bơi lên tầng mặt.")

    return rules


def seed_if_empty(force: bool = False) -> dict:
    init_schema()
    with get_db() as db:
        existing_products = db.fetchone("SELECT COUNT(*) AS cnt FROM products")
        if existing_products and int(existing_products["cnt"]) > 0 and not force:
            return {"seeded": False, "products": int(existing_products["cnt"])}

        if force:
            for tbl in (
                "reviews",
                "order_items",
                "orders",
                "compatibility_rules",
                "fish_biological_profiles",
                "products",
                "categories",
                "users",
            ):
                db.execute(f"DELETE FROM {tbl}")

        # 1. Categories
        cat_ids: dict[str, int] = {}
        for name, ctype in CATEGORIES:
            cid = db.insert("INSERT INTO categories (name, type) VALUES (?, ?)", (name, ctype))
            cat_ids[name] = cid

        # 2. Products (36 Fish + 20 Accessories = 56 Products)
        fish_ids: dict[str, int] = {}
        all_product_ids: list[tuple[int, float]] = []

        for item in FISH_PRODUCTS:
            cat_name, name, price, stock, slug, c1, c2, desc, sci, min_p, max_p, min_t, max_t, temp_type, size_cm = item
            img_url = _generate_product_svg(slug, name, c1, c2, is_fish=True)
            pid = db.insert(
                """
                INSERT INTO products (category_id, name, price, stock_quantity, image_url, description)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cat_ids[cat_name], name, price, stock, img_url, desc),
            )
            db.execute(
                """
                INSERT INTO fish_biological_profiles
                    (product_id, scientific_name, min_ph, max_ph, min_temp, max_temp, temperament, max_size_cm)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (pid, sci, min_p, max_p, min_t, max_t, temp_type, size_cm),
            )
            fish_ids[name] = pid
            all_product_ids.append((pid, float(price)))

        for item in ACCESSORY_PRODUCTS:
            cat_name, name, price, stock, slug, c1, c2, desc = item
            img_url = _generate_product_svg(slug, name, c1, c2, is_fish=False)
            pid = db.insert(
                """
                INSERT INTO products (category_id, name, price, stock_quantity, image_url, description)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cat_ids[cat_name], name, price, stock, img_url, desc),
            )
            all_product_ids.append((pid, float(price)))

        # 3. Compatibility Rules (120+ rules)
        rules = _build_compatibility_rules(fish_ids)
        for a_id, b_id, status, reason in rules:
            db.insert(
                """
                INSERT INTO compatibility_rules (species_a_id, species_b_id, status, reason)
                VALUES (?, ?, ?, ?)
                """,
                (a_id, b_id, status, reason),
            )

        # 4. Users (1 Admin + 24 Customers = 25 users)
        now = datetime.now(timezone.utc)
        admin_pw = hash_password("Admin@123")
        cust_pw = hash_password("123456")

        db.insert(
            """
            INSERT INTO users (full_name, email, password_hash, phone, address, role, created_at)
            VALUES (?, ?, ?, ?, ?, 'ADMIN', ?)
            """,
            ("Trần Duy Minh (Admin)", "admin@aquabio.vn", admin_pw, "0374473888", "Khoa CNTT, ĐH CNTT & TT Thái Nguyên", now.strftime("%Y-%m-%d %H:%M:%S")),
        )

        customer_names = [
            "Đàm Long Nhật", "Nguyễn Minh Anh", "Lê Hoàng Nam", "Phạm Thu Hà",
            "Vũ Đức Thịnh", "Trần Bảo Ngọc", "Hoàng Gia Huy", "Bùi Khánh Linh",
            "Đỗ Quang Khải", "Ngô Thanh Tâm", "Dương Tuấn Kiệt", "Lý Hải Yến",
            "Phan Anh Dũng", "Đinh Thùy Trang", "Võ Thành Đạt", "Trịnh Mai Phương",
            "Chu Văn Sơn", "Lương Ngọc Hân", "Mai Xuân Trường", "Tạ Hồng Nhung",
            "Kiều Quốc Bảo", "Hà Phương Thảo", "Lâm Tiến Mạnh", "Đoàn Minh Tú",
        ]
        cities = [
            "TP. Thái Nguyên", "Q. Cầu Giấy, Hà Nội", "Q. Hoàn Kiếm, Hà Nội",
            "TP. Bắc Ninh", "TP. Hải Phòng", "Q. Bình Thạnh, TP.HCM", "TP. Đà Nẵng",
        ]
        customer_ids: list[tuple[int, str]] = []
        for idx, cname in enumerate(customer_names):
            email = "nhat.dam@aquabio.vn" if idx == 0 else f"khach{idx+1}@aquabio.vn"
            phone = "0366505122" if idx == 0 else f"09{10000000 + idx * 13579:08d}"[:10]
            addr = f"Số {12 + idx * 3} Đường Z115, {cities[idx % len(cities)]}"
            created = (now - timedelta(days=95 - idx * 2)).strftime("%Y-%m-%d %H:%M:%S")
            uid = db.insert(
                """
                INSERT INTO users (full_name, email, password_hash, phone, address, role, created_at)
                VALUES (?, ?, ?, ?, ?, 'CUSTOMER', ?)
                """,
                (cname, email, cust_pw, phone, addr, created),
            )
            customer_ids.append((uid, addr))

        # 5. Orders & Order Items (60 orders, ~140 order items)
        rng = random.Random(20261203)
        methods = ["COD", "VNPAY", "MOMO"]
        statuses = ["COMPLETED", "COMPLETED", "COMPLETED", "SHIPPING", "CONFIRMED", "PENDING", "CANCELLED"]
        order_count = 0
        for i in range(60):
            uid, addr = customer_ids[i % len(customer_ids)]
            method = methods[i % len(methods)]
            ostatus = statuses[i % len(statuses)]
            if ostatus == "CANCELLED":
                pstatus = "FAILED" if method != "COD" else "UNPAID"
            elif ostatus in ("COMPLETED", "CONFIRMED", "SHIPPING") and method != "COD":
                pstatus = "PAID"
            elif ostatus == "COMPLETED" and method == "COD":
                pstatus = "PAID"
            else:
                pstatus = "UNPAID"

            created_dt = (now - timedelta(days=rng.randint(0, 88), hours=rng.randint(0, 23))).strftime("%Y-%m-%d %H:%M:%S")
            chosen = rng.sample(all_product_ids, rng.randint(2, 4))
            items_data = []
            total = 0.0
            for pid, unit_price in chosen:
                qty = rng.randint(1, 4)
                total += unit_price * qty
                items_data.append((pid, qty, unit_price))

            oid = db.insert(
                """
                INSERT INTO orders (user_id, total_amount, shipping_address, payment_method, payment_status, order_status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (uid, round(total, 2), addr, method, pstatus, ostatus, created_dt),
            )
            for pid, qty, unit_price in items_data:
                db.insert(
                    """
                    INSERT INTO order_items (order_id, product_id, quantity, unit_price)
                    VALUES (?, ?, ?, ?)
                    """,
                    (oid, pid, qty, unit_price),
                )
            order_count += 1

        # 6. Reviews (75 reviews)
        positive_comments = [
            "Cá khỏe, bơi lanh lợi ngay khi thả bể. Đóng gói có túi oxy rất cẩn thận.",
            "Màu sắc lên cực đẹp đúng như mô tả, tính năng kiểm tra tương thích giúp mình tránh thả nhầm cá dữ.",
            "Giao hàng nhanh, nhân viên tư vấn chuẩn thông số pH và nhiệt độ bể.",
            "Phụ kiện chạy êm, bộ lọc khỏe giúp nước trong veo sau 1 ngày.",
            "Rất ưng ý! Ghép đàn Neon với Rummy Nose bơi theo đàn nhìn cực kỳ thư giãn.",
            "Thanh toán MoMo sandbox mượt mà, hàng sống về khỏe 100%.",
        ]
        review_count = 0
        for i in range(75):
            uid, _ = customer_ids[i % len(customer_ids)]
            pid, _ = all_product_ids[i % len(all_product_ids)]
            rating = rng.choice([4, 5, 5, 5, 4, 3])
            comment = positive_comments[i % len(positive_comments)]
            db.insert(
                "INSERT INTO reviews (user_id, product_id, rating, comment) VALUES (?, ?, ?, ?)",
                (uid, pid, rating, comment),
            )
            review_count += 1

        return {
            "seeded": True,
            "products": len(all_product_ids),
            "rules": len(rules),
            "users": len(customer_ids) + 1,
            "orders": order_count,
            "reviews": review_count,
        }


if __name__ == "__main__":
    result = seed_if_empty(force=True)
    print("Seed completed:", result)
