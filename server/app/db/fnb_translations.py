"""Từ điển dịch thuật ẩm thực F&B song ngữ Việt - Anh chuẩn hóa cho PTC1.

Cung cấp:
- DISH_TRANSLATIONS: Ánh xạ 100% các món ăn trong hệ thống sang (name_en, description_en).
- THEME_DESCRIPTIONS_EN: Mô tả phong cách ẩm thực tiếng Anh cho 38 chủ đề quán ăn.
- get_dish_translation(name): Hàm tra cứu bản dịch món ăn an toàn kèm fallback.
- get_restaurant_description_en(theme, name, address): Sinh mô tả tiếng Anh cho quán ăn.
"""

from typing import Dict, Tuple, Optional

# ---------------------------------------------------------------------------
# 1. BẢNG DỊCH 145 MÓN ĂN CHUẨN F&B (name_en, description_en)
# ---------------------------------------------------------------------------
DISH_TRANSLATIONS: Dict[str, Tuple[str, str]] = {
    # --- PHỞ ---
    "Phở bò tái lăn đặc biệt": (
        "Special Stir-fried Rare Beef Pho",
        "Traditional flat rice noodles topped with wok-seared rare beef, garlic, and fresh herbs in rich bone broth.",
    ),
    "Phở bò chín nạm gầu giòn": (
        "Well-done Flank & Brisket Beef Pho",
        "Aromatic beef noodle soup with tender well-done flank and crunchy brisket slices.",
    ),
    "Phở gà ta đùi xé da giòn": (
        "Free-range Chicken Pho with Crispy Skin",
        "Delicate chicken noodle soup with shredded free-range chicken thigh and fragrant lime leaves.",
    ),
    "Quẩy giòn vàng ruộm ăn phở": (
        "Crispy Golden Fried Dough Crullers",
        "Crispy deep-fried dough sticks, the perfect crunchy accompaniment for hot pho soup.",
    ),
    "Trứng gà ta trần nước dùng": (
        "Poached Free-range Egg in Broth",
        "Soft-poached fresh egg gently cooked in rich aromatic beef broth.",
    ),

    # --- BÚN CHẢ ---
    "Bún chả nướng than hoa truyền thống": (
        "Hanoi Charcoal-Grilled Pork with Rice Noodles",
        "Smoky charcoal-grilled pork patties and belly served with rice vermicelli, fresh herbs, and dipping sauce.",
    ),
    "Nem cua bể giòn rụm Hải Phòng": (
        "Hai Phong Crispy Crab Spring Rolls",
        "Crispy square spring rolls generously stuffed with fresh sea crab meat, minced pork, and mushrooms.",
    ),
    "Chả que tre nướng than hoa": (
        "Bamboo-Skewered Grilled Pork Patties",
        "Pork patties grilled on traditional bamboo skewers over hot coals for extra fragrance.",
    ),

    # --- BÚN ĐẬU ---
    "Mẹt bún đậu mắm tôm thập cẩm đặc biệt": (
        "Special Mixed Bun Dau Platter",
        "Platter of crispy fried tofu, boiled pork belly, green rice sausage, and rice vermicelli with fermented shrimp paste.",
    ),
    "Chả cốm Hà Nội chiên giòn rụm": (
        "Crispy Hanoi Green Rice Sausage",
        "Fried pork sausage patties infused with fragrant autumn young green rice.",
    ),
    "Nem chua rán giòn rụm phố cổ": (
        "Old Quarter Crispy Fried Fermented Pork Rolls",
        "Golden crispy coated fermented pork rolls, a beloved Hanoi street food snack.",
    ),
    "Lòng dồi chiên giòn thơm nức": (
        "Crispy Fried Pork Intestine & Blood Sausage",
        "Deep-fried pork sausage and intestines stuffed with fresh aromatic herbs.",
    ),

    # --- BÚN BÒ HUẾ ---
    "Bún bò Huế đặc biệt giò nạm gầu": (
        "Hue Special Spicy Beef Noodle Soup",
        "Spicy lemongrass-infused beef noodle soup with pork knuckle, tender flank, and beef brisket.",
    ),
    "Bún bò Huế bắp hoa chả cua": (
        "Hue Beef Shank & Crab Patty Noodle Soup",
        "Hearty Hue noodles served with premium marbled beef shank and savory crab meat patties.",
    ),
    "Bún giò gân cay nồng xứ Huế": (
        "Spicy Hue Pork Knuckle & Tendon Noodle Soup",
        "Rich and spicy broth served with gelatinous beef tendon and tender stewed pork knuckle.",
    ),

    # --- BÚN CÁ ---
    "Bún cá rô đồng chiên giòn ngọt nước": (
        "Crispy Field Anabas Fish Noodle Soup",
        "Sweet fish broth served with crispy golden-fried field anabas fish fillets and water dropwort.",
    ),
    "Bún cá cay Hải Phòng chả cá măng chua": (
        "Hai Phong Spicy Fish & Sour Bamboo Noodle Soup",
        "Spicy and tangy noodle soup with crispy fish, fish cakes, and pickled sour bamboo shoots.",
    ),
    "Bún cá thu biển chả mực Hạ Long": (
        "Mackerel & Ha Long Squid Patty Noodle Soup",
        "Savory sea mackerel soup served with authentic hand-pounded Ha Long crispy squid patties.",
    ),

    # --- BÚN RIÊU ---
    "Bún riêu cua bắp bò sườn sụn tóp mỡ": (
        "Crab Paste Noodle Soup with Beef Shank & Pork Cartilage",
        "Tangy tomato and freshwater crab roe soup topped with beef shank, crunchy pork cartilage, and crispy pork rinds.",
    ),
    "Bánh đa cua Hải Phòng đỏ au chả lá lốt": (
        "Hai Phong Red Noodle Soup with Betel Leaf Pork Rolls",
        "Chewy red rice noodles in savory crab broth served with aromatic grilled pork rolls wrapped in wild betel leaves.",
    ),
    "Bún riêu ốc chuối đậu tía tô": (
        "Crab & Snail Noodle Soup with Green Banana & Tofu",
        "Tangy freshwater crab broth cooked with crunchy river snails, braised green banana, fried tofu, and fresh perilla.",
    ),

    # --- BÚN TRỘN / PHỞ TRỘN ---
    "Phở gà trộn chua ngọt đậu phộng hành phi": (
        "Sweet & Sour Dry Chicken Pho",
        "Dry tossed flat rice noodles with shredded chicken, peanuts, crispy shallots, and sweet-sour dressing.",
    ),
    "Bún bò trộn Nam Bộ thanh mát": (
        "Southern Vietnamese Dry Beef Noodle Bowl",
        "Fresh vermicelli tossed with stir-fried beef, roasted peanuts, crispy shallots, and sweet fish sauce dressing.",
    ),
    "Miến lươn trộn sốt me chua cay": (
        "Dry Glass Noodles with Crispy Eel & Tamarind Sauce",
        "Crispy fried swamp eel tossed with chewy glass noodles, fresh herbs, and sweet-spicy tamarind sauce.",
    ),

    # --- CƠM TẤM ---
    "Cơm tấm sườn bì chả trứng ốp la": (
        "Saigon Broken Rice with Pork Chop, Skin, Egg Meatloaf & Fried Egg",
        "Classic broken rice platter with marinated charcoal-grilled pork chop, shredded pork skin, steamed egg meatloaf, and sunny-side egg.",
    ),
    "Cơm tấm đùi gà nướng mỡ hành": (
        "Broken Rice with Scallion-Oil Grilled Chicken Leg",
        "Fragrant broken rice topped with juicy marinated chicken leg glazed in rich scallion oil.",
    ),
    "Cơm tấm sườn cây nướng mật ong": (
        "Broken Rice with Honey-Glazed Pork Ribs",
        "Steamed broken rice served with caramelized tender pork spare ribs basted with natural honey.",
    ),

    # --- CƠM GÀ ---
    "Cơm gà xối mỡ giòn da hạt dẻo": (
        "Crispy Skin Fried Chicken Rice",
        "Fluffy yellow seasoned rice served with deep-fried chicken leg with ultra-crispy skin.",
    ),
    "Cơm gà xé phay bóp hành tây rau răm": (
        "Hoi An Shredded Chicken Salad Rice",
        "Turmeric seasoned rice served with hand-shredded chicken tossed with sweet onions and Vietnamese coriander.",
    ),
    "Cơm gà nướng sốt cay mật ong": (
        "Honey Chili Glazed Grilled Chicken Rice",
        "Flavorful savory rice topped with grilled chicken coated in sweet and spicy honey chili glaze.",
    ),

    # --- CƠM NIÊU ---
    "Cơm niêu cá bống kho tộ đậm đà": (
        "Claypot Rice with Caramelized Goby Fish",
        "Crusty golden claypot rice served with savory slow-braised goby fish in rich caramelized fish sauce.",
    ),
    "Cơm niêu bò sốt tiêu đen cháy 2 mặt": (
        "Double-Crusted Claypot Rice with Black Pepper Beef",
        "Crispy double-crusted claypot rice topped with tender beef slices in fragrant black pepper sauce.",
    ),
    "Cơm niêu gà sốt nấm cháy giòn": (
        "Crispy Claypot Rice with Mushroom Chicken",
        "Crispy scorched bottom claypot rice served with tender braised chicken and shiitake mushrooms.",
    ),
    "Cơm niêu nấm kho tiêu chay thanh tịnh": (
        "Vegetarian Claypot Rice with Peppered Braised Mushrooms",
        "Wholesome claypot rice served with assorted mushrooms slow-simmered in rich vegetarian pepper sauce.",
    ),

    # --- CƠM BÌNH DÂN ---
    "Suất cơm sườn rim chua ngọt đậm vị": (
        "Sweet & Sour Braised Pork Ribs Rice Platter",
        "Steamed rice platter served with tender braised pork ribs in rich sweet and tangy sauce.",
    ),
    "Suất cơm thịt kho tàu trứng cút béo ngậy": (
        "Caramelized Pork Belly & Quail Eggs Rice Platter",
        "Traditional comforting rice served with melt-in-mouth braised pork belly and quail eggs in coconut water.",
    ),
    "Suất cơm đùi gà chiên nước mắm tỏi ớt": (
        "Garlic Chili Fish Sauce Fried Chicken Rice",
        "Home-style rice meal served with crispy chicken leg glazed in sweet-savory garlic fish sauce.",
    ),

    # --- XÔI ---
    "Xôi xéo mỡ hành ruốc thịt thơm bùi": (
        "Xoi Xeo Sticky Rice with Mung Bean & Pork Floss",
        "Steamed yellow sticky rice topped with sliced buttery mung bean paste, golden scallion oil, and savory pork floss.",
    ),
    "Xôi thịt kho trứng lòng đào béo ngậy": (
        "Sticky Rice with Braised Pork & Soft-Boiled Egg",
        "Steamed sticky rice drenched in savory braised pork sauce, served with tender pork belly and soft-boiled egg.",
    ),
    "Xôi gà xé nấm hương thơm lừng": (
        "Shredded Chicken & Shiitake Mushroom Sticky Rice",
        "Fragrant sticky rice topped with shredded seasoned chicken, sautéed shiitake mushrooms, and crispy shallots.",
    ),
    "Xôi chả mực giòn dai nóng hổi": (
        "Hot Sticky Rice with Ha Long Squid Patties",
        "Steamed glutinous rice served with crispy golden hand-pounded squid patties.",
    ),

    # --- CHÁO ---
    "Cháo sườn sụn niêu đất quẩy giòn": (
        "Claypot Pork Cartilage Congee with Crullers",
        "Silky smooth rice porridge simmered with crunchy pork cartilage, topped with pepper and crispy crullers.",
    ),
    "Cháo ếch Singapore niêu đất cay nồng": (
        "Singapore-Style Spicy Claypot Frog Congee",
        "Piping hot fragrant white congee served with tender frog meat braised in sweet-spicy thick soy glaze.",
    ),
    "Cháo gà ta hạt sen bùi ngọt": (
        "Free-range Chicken & Lotus Seed Congee",
        "Nourishing rice porridge slow-cooked with shredded free-range chicken and tender sweet lotus seeds.",
    ),
    "Cháo lòng heo hạt gạo hoa vàng": (
        "Traditional Pork Offal Congee",
        "Savory rice porridge infused with pork broth, served with assorted poached pork offal and blood sausage.",
    ),

    # --- BÁNH MÌ ---
    "Bánh mì pate chả thịt nguội giòn rụm": (
        "Classic Crispy Banh Mi with Cold Cuts & Pate",
        "Crispy baguette packed with rich pork liver pate, Vietnamese ham, pork cold cuts, cucumber, and cilantro.",
    ),
    "Bánh mì chảo thập cẩm pate trứng xúc xích": (
        "Sizzling Pan Banh Mi with Pate, Egg & Sausage",
        "Hot cast-iron pan with sizzling sunny-side egg, creamy pate, sausage, and savory gravy served with warm baguette.",
    ),
    "Bánh mì bò sốt tiêu đen phô mai": (
        "Cheesy Black Pepper Beef Banh Mi",
        "Toasted baguette filled with tender beef strips sautéed in fragrant black pepper sauce and melted cheese.",
    ),
    "Bánh mì que cay Hải Phòng nướng giòn": (
        "Hai Phong Spicy Baguette Stick",
        "Crispy slender baguette stick stuffed with rich pork pate and spicy homemade chili sauce.",
    ),

    # --- BÁNH CUỐN ---
    "Bánh cuốn nóng chả lụa hành phi thơm nức": (
        "Steamed Rice Rolls with Pork Ham & Crispy Shallots",
        "Delicate steamed rice batter rolls filled with minced pork and wood-ear mushrooms, topped with pork roll and fried shallots.",
    ),
    "Bánh cuốn thịt nướng than hoa": (
        "Steamed Rice Rolls with Charcoal-Grilled Pork",
        "Silky steamed rice rolls served with smoky charcoal-grilled pork and sweet-sour dipping broth.",
    ),
    "Bánh cuốn trứng lòng đào béo ngậy": (
        "Soft-Yolk Steamed Egg Rice Rolls",
        "Delicate rice crêpe steamed with a rich runny egg yolk inside, served with savory dipping sauce.",
    ),

    # --- BÁNH XÈO ---
    "Bánh xèo giòn rụm tôm nhảy miền Tây": (
        "Crispy Mekong Delta Sizzling Rice Pancake",
        "Giant crispy turmeric crepe stuffed with sweet fresh shrimp, pork slices, bean sprouts, and wrapped in fresh greens.",
    ),
    "Bánh khọt tôm thịt nước cốt dừa": (
        "Mini Coconut Savory Shrimp Pancakes",
        "Crispy mini pancake cups filled with sweet shrimp and pork, drizzled with rich coconut cream.",
    ),
    "Ram bắp giòn rụm sốt tương ngọt": (
        "Crispy Sweet Corn Spring Rolls",
        "Crispy golden rolls filled with sweet fresh corn, served with sweet dipping sauce.",
    ),

    # --- NEM NƯỚNG ---
    "Suất nem nướng Nha Trang cuốn bánh tráng": (
        "Nha Trang Grilled Pork Roll Platter",
        "Grilled seasoned pork skewers served with crispy fried rice paper rolls, fresh herbs, green mango, and warm peanut dip.",
    ),
    "Bún trộn nem nướng rau sống thanh mát": (
        "Dry Vermicelli with Grilled Pork Skewers",
        "Fresh rice noodles topped with sliced grilled pork skewers, roasted peanuts, and sweet-savory fish sauce.",
    ),
    "Nem lụi nướng sả cây thơm lừng": (
        "Lemongrass-Skewered Grilled Pork Sausage",
        "Minced seasoned pork wrapped around fragrant lemongrass stalks and char-grilled over hot coals.",
    ),

    # --- ỐC & HẢI SẢN ---
    "Ốc hương xào bơ tỏi thơm nức mũi": (
        "Garlic Butter Sautéed Sweet Snails",
        "Sweet sea snails wok-tossed in fragrant rich garlic butter sauce, perfect for dipping bread.",
    ),
    "Hàu sữa nướng mỡ hành phô mai": (
        "Grilled Oysters with Scallion Oil & Cheese",
        "Fresh plump oysters grilled on half-shell topped with scallion oil, roasted peanuts, and melted cheese.",
    ),
    "Ốc móng tay xào rau muống tỏi giòn": (
        "Wok-tossed Razor Clams with Morning Glory & Garlic",
        "Fresh razor clams stir-fried with crunchy water spinach and fragrant garlic.",
    ),
    "Ngao hoa hấp sả ớt ngọt nước": (
        "Steamed Flower Clams with Lemongrass & Chili",
        "Fresh sweet clams steamed in aromatic lemongrass and chili broth.",
    ),

    # --- LẨU & NƯỚNG ---
    "Set nướng chảo bơ bò tảng sốt me cay": (
        "Sizzling Butter Beef Steak with Spicy Tamarind Glaze",
        "Tender thick beef steak seared in butter on a tabletop griddle with sweet and spicy tamarind dipping sauce.",
    ),
    "Set lẩu Thái Tomyum hải sản chua cay": (
        "Thai Spicy & Sour Seafood Tom Yum Hotpot",
        "Fragrant spicy and sour hotpot soup with lemongrass, kaffir lime, tiger prawns, squid, and seasonal greens.",
    ),
    "Nầm heo nướng sốt sa tế xèo xèo": (
        "Sizzling Pork Udder with Spicy Satay Sauce",
        "Marinated crunchy pork udder grilled with spicy aromatic satay chili sauce.",
    ),
    "Lẩu riêu cua bắp bò sườn sụn đồng quê": (
        "Field Crab Hotpot with Beef Shank & Pork Cartilage",
        "Rich and tangy field crab broth hotpot served with tender beef shank, crispy pork cartilage, fried tofu, and fresh greens.",
    ),

    # --- DÊ NÚI ---
    "Dê tái chanh hoa chuối giòn bùi": (
        "Lime-Cured Rare Goat with Banana Blossom",
        "Tender steamed goat meat cured in fresh lime juice, tossed with shredded banana blossom and roasted sesame.",
    ),
    "Dê nướng tảng than hoa thơm lừng": (
        "Charcoal-Grilled Mountain Goat Cutlet",
        "Thick cut of seasoned mountain goat grilled over charcoal until juicy and tender, served with ginger soy dip.",
    ),
    "Dê xào lăn sả ớt cốt dừa béo bùi": (
        "Wok-Seared Goat with Lemongrass, Chili & Coconut Cream",
        "Tender goat meat sautéed with fragrant lemongrass, chili, and rich coconut milk.",
    ),
    "Lẩu dê thuốc bắc niêu đất bổ dưỡng": (
        "Nutritious Herbal Mountain Goat Claypot Hotpot",
        "Slow-simmered aromatic herbal broth with tender goat meat, lotus seeds, and traditional Chinese herbs.",
    ),

    # --- VỊT & NGAN ---
    "Ngan cháy tỏi thơm lừng giòn bì": (
        "Crispy Garlic-Seared Muscovy Duck",
        "Succulent muscovy duck meat wok-seared with an abundance of fragrant golden crispy garlic cloves.",
    ),
    "Vịt cỏ nướng than hoa lá móc mật": (
        "Charcoal-Grilled Grass Duck with Clausena Leaves",
        "Free-range small duck marinated with fragrant clausena leaves and roasted over hot charcoal.",
    ),
    "Bún ngan măng chua tiết nóng": (
        "Muscovy Duck & Sour Bamboo Noodle Soup",
        "Clear rich duck broth served with tender duck slices, sour bamboo shoots, and fresh rice vermicelli.",
    ),
    "Vịt om sấu chua thanh nóng hổi": (
        "Braised Duck with Sour Indochina Dracontomelon Fruit",
        "Tender duck stewed with sour dracontomelon fruit, taro, and lemongrass in savory claypot broth.",
    ),

    # --- GÀ ---
    "Gà ta luộc lá chanh da giòn thịt ngọt": (
        "Boiled Free-range Chicken with Kaffir Lime Leaves",
        "Classic whole poached free-range chicken with golden crispy skin, served with lime leaves and salt-pepper dip.",
    ),
    "Gà nướng lu than hoa ớt hiểm xôi cháy": (
        "Jar-Roasted Chili Chicken with Scorched Sticky Rice",
        "Clay jar-roasted whole chicken with bird's eye chili, served with crispy toasted sticky rice.",
    ),
    "Gà chiên nước mắm thơm lừng giòn rụm": (
        "Crispy Fried Chicken Glazed in Savory Fish Sauce",
        "Crispy deep-fried chicken wings and drumsticks tossed in caramelized garlic fish sauce.",
    ),
    "Lẩu gà lá é chua cay thơm nồng": (
        "Chicken Hotpot with E-Leaves (Fragrant & Tangy)",
        "Flavorful simmered free-range chicken hotpot infused with aromatic white basil (e-leaves), chili, and bamboo shoots.",
    ),

    # --- ĐỒ CHAY ---
    "Phở nấm hương đậu hũ chay ngọt thanh": (
        "Vegetarian Pho with Shiitake Mushrooms & Tofu",
        "Delicate plant-based broth infused with roasted spices, served with fresh noodles, shiitake mushrooms, and tofu.",
    ),
    "Bún riêu chay nấu sữa đậu nành nấm đùi gà": (
        "Vegan Crab Paste Noodle Soup with Soy Milk & King Oyster Mushrooms",
        "Plant-based version of bun rieu made with rich soy milk broth, king oyster mushrooms, and fried tofu.",
    ),
    "Nem nấm chay chiên giòn sốt mè rang": (
        "Crispy Mushroom Spring Rolls with Toasted Sesame Dip",
        "Golden fried spring rolls stuffed with wood-ear, enoki, and shiitake mushrooms, served with roasted sesame sauce.",
    ),
    "Lẩu nấm thiên nhiên dưỡng sinh": (
        "Wholesome Natural Wild Mushroom Hotpot",
        "Nutritious clear broth simmered with assorted natural mushrooms, fresh tofu, and seasonal greens.",
    ),

    # --- SUSHI & NHẬT ---
    "Set Nigiri cá hồi và cá ngừ đại dương": (
        "Fresh Salmon & Tuna Nigiri Sushi Set",
        "Hand-pressed seasoned sushi rice topped with premium fresh Norwegian salmon and oceanic tuna slices.",
    ),
    "Maki tôm chiên Tempura sốt cay": (
        "Crispy Shrimp Tempura Maki Roll with Spicy Mayo",
        "Sushi roll stuffed with crispy golden shrimp tempura, cucumber, and drizzled with spicy Japanese mayo.",
    ),
    "Mì Udon hải sản nước tương Nhật": (
        "Japanese Seafood Udon Noodle Soup",
        "Thick and chewy wheat udon noodles in savory dashi broth with shrimp, squid, and narutomaki fish cake.",
    ),
    "Cơm lươn Nhật nướng sốt Teriyaki đậm đà": (
        "Grilled Eel Unadon with Sweet Teriyaki Glaze",
        "Steamed Japanese rice topped with tender grilled freshwater eel basted in rich caramelized teriyaki sauce.",
    ),

    # --- HÀN QUỐC & MÌ CAY ---
    "Mì cay cấp độ Hàn Quốc hải sản": (
        "Korean Spicy Seafood Noodle Soup",
        "Fiery Korean ramen served with shrimp, squid, sausage, and enoki mushrooms in spicy kimchi broth.",
    ),
    "Mì cay ba chỉ bò Mỹ nấm kim châm": (
        "Korean Spicy Beef Noodle Soup",
        "Spicy Korean noodle soup loaded with thinly sliced US beef belly and enoki mushrooms.",
    ),
    "Tokbokki phô mai cay sốt Hàn Quốc": (
        "Spicy Korean Rice Cakes with Melted Cheese",
        "Chewy Korean rice cakes and fish cakes simmered in sweet-spicy gochujang chili sauce topped with melted mozzarella.",
    ),
    "Kimbap chiên xù sốt mayonnaise": (
        "Crispy Panko Fried Korean Kimbap",
        "Seaweed rice roll filled with vegetables and sausage, coated in panko breadcrumbs, deep-fried until crispy.",
    ),

    # --- PIZZA & FASTFOOD ---
    "Pizza hải sản sốt phô mai Mozzarella": (
        "Seafood Delight Mozzarella Pizza",
        "Crispy hand-tossed pizza crust topped with shrimp, squid, bell peppers, tomato sauce, and stretchy mozzarella.",
    ),
    "Burger bò phô mai 2 tầng đẫm sốt": (
        "Double Beef & Melted Cheese Burger",
        "Juicy double grilled beef patties with melted cheddar cheese, crisp lettuce, pickles, and signature burger sauce.",
    ),
    "Gà rán giòn rụm sốt cay ngọt": (
        "Crispy Fried Chicken with Sweet & Spicy Glaze",
        "Crunchy golden fried chicken pieces coated in sticky Korean sweet and mild chili sauce.",
    ),
    "Khoai tây chiên giòn xóc phô mai": (
        "Crispy French Fries Tossed in Cheese Powder",
        "Golden fried potato batons tossed in savory sweet cheese powder.",
    ),

    # --- CÀ PHÊ ---
    "Cà phê nâu đá truyền thống Đắk Lắk": (
        "Traditional Dak Lak Iced Milk Coffee",
        "Strong dark drip coffee blended with sweet condensed milk and crushed ice.",
    ),
    "Cà phê đen đá phin nguyên chất": (
        "Authentic Pure Black Drip Coffee with Ice",
        "Bold and aromatic Vietnamese slow-drip black coffee served over ice.",
    ),
    "Bạc xỉu ba tầng thơm ngậy sữa tươi": (
        "Three-Layered Creamy White Coffee (Bac Xiu)",
        "Layers of sweet condensed milk, fresh milk, and a delicate crown of dark drip coffee.",
    ),
    "Cà phê muối biển béo ngậy kem cheese": (
        "Salted Cream Foam Iced Coffee",
        "Bold Vietnamese coffee topped with velvety salted cheese foam for a delightful sweet-salty balance.",
    ),

    # --- TRÀ SỮA ---
    "Trà sữa trân châu hoàng gia đậm vị": (
        "Royal Classic Black Milk Tea with Tapioca Pearls",
        "Rich and creamy black milk tea brewed with premium tea leaves, served with chewy brown sugar pearls.",
    ),
    "Trà sữa nướng trân châu đường đen": (
        "Roasted Milk Tea with Brown Sugar Pearls",
        "Caramelized roasted milk tea with rich roasted tea aroma and warm brown sugar boba.",
    ),
    "Trà ô long sen vàng kem cheese béo ngậy": (
        "Golden Lotus Oolong Tea with Cheese Foam",
        "Fragrant roasted oolong tea infused with sweet lotus seeds, crowned with thick savory cheese foam.",
    ),
    "Trà đào cam sả hạt chia tươi mát": (
        "Peach Orange Lemongrass Tea with Chia Seeds",
        "Refreshing cold-brewed tea infused with juicy peaches, fresh orange slices, fragrant lemongrass, and chia seeds.",
    ),

    # --- CHÈ & TRÁNG MIỆNG ---
    "Chè bưởi An Giang cùi giòn cốt dừa": (
        "An Giang Pomelo Sweet Soup with Coconut Cream",
        "Traditional sweet soup with crunchy candied pomelo rind and yellow mung beans in rich coconut cream.",
    ),
    "Chè sầu riêng cốt dừa thạch dừa giòn": (
        "Durian Coconut Sweet Soup with Coconut Jelly",
        "Decadent sweet soup featuring real fragrant durian puree, creamy coconut milk, and crunchy jelly.",
    ),
    "Tào phớ thạch trân châu đường đen": (
        "Silky Tofu Pudding with Brown Sugar Pearls",
        "Silky soft soybean pudding in sweet ginger syrup topped with chewy brown sugar boba.",
    ),
    "Sữa chua mít nếp cẩm hạt sen": (
        "Jackfruit & Black Sticky Rice Yogurt Bowl",
        "Refreshing creamy yogurt served with sweet ripe jackfruit strips, purple sticky rice, and lotus seeds.",
    ),

    # --- BÁNH TRÁNG & ĂN VẶT ---
    "Bánh tráng nướng mỡ hành trứng cút giòn rụm": (
        "Grilled Dalat Rice Paper Pizza",
        "Crispy grilled rice paper topped with quail eggs, scallion oil, dried shrimp, pork floss, and chili mayo.",
    ),
    "Bánh tráng cuộn sốt bơ béo ngậy": (
        "Rolled Rice Paper with Rich Butter Sauce",
        "Chewy rice paper rolls stuffed with pork floss and fried shallots, drizzled with rich golden butter sauce.",
    ),
    "Cút lộn xào me chua ngọt đậm đà": (
        "Stir-fried Quail Eggs in Tangy Tamarind Glaze",
        "Tender quail eggs sautéed in sweet, sour, and spicy tamarind sauce, topped with peanuts and Vietnamese coriander.",
    ),
    "Khoai lang kén chiên vàng thơm ngậy": (
        "Golden Fried Sweet Potato Cocoon Bites",
        "Crispy fried sweet potato dumplings with a soft coconut-infused center and sesame crust.",
    ),
    "Chân gà sả tắc chua cay giòn sần sật": (
        "Crispy Pickled Chicken Feet with Lemongrass & Calamansi",
        "Crunchy deboned chicken feet pickled in sweet, sour, and spicy calamansi juice infused with fresh lemongrass and chili.",
    ),

    # --- BIA NHẬU ---
    "Bò xào cần tỏi đĩa lớn nhắm bia": (
        "Wok-fried Beef with Celery & Garlic",
        "Tender beef slices flash-sautéed with crunchy celery, sweet onions, and fragrant garlic.",
    ),
    "Mực khô nướng than hoa xé sợi": (
        "Charcoal-Grilled Shredded Dried Squid",
        "Smoky grilled dried squid hand-shredded into chewy savory strips, served with chili sauce.",
    ),
    "Lạc luộc & lạc rang muối giòn bùi": (
        "Boiled & Salt-Roasted Peanut Platter",
        "Classic beer snack combo of sweet boiled peanuts and crunchy salt-roasted peanuts.",
    ),
    "Chả nướng que tre vàng ươm": (
        "Golden Bamboo-Skewered Grilled Pork Patties",
        "Tender minced meat wrapped on natural bamboo skewers and charcoal-grilled to golden perfection.",
    ),

    # --- CỖ BÁT TRÀNG TRUYỀN THỐNG ---
    "Canh măng mực Bát Tràng truyền thống": (
        "Bat Trang Traditional Dried Squid & Bamboo Shoot Soup",
        "Aristocratic Bat Trang ceremonial soup with julienned dried squid and tender dried bamboo shoots.",
    ),
    "Su hào xào mực giòn ngọt làng gốm": (
        "Stir-fried Kohlrabi with Dried Squid",
        "Crisp julienned kohlrabi stir-fried with fragrant shredded dried squid in village banquet style.",
    ),
    "Chim câu hầm hạt sen cốm xanh": (
        "Braised Pigeon with Lotus Seeds & Green Rice",
        "Slow-braised tender pigeon stewed with aromatic lotus seeds and sweet young green rice.",
    ),
    "Chả tôm chiên giòn mâm cỗ truyền thống": (
        "Traditional Golden Fried Shrimp Patties",
        "Crunchy deep-fried shrimp patties served at traditional northern Vietnamese wedding feasts.",
    ),

    # --- TÂY BẮC ---
    "Thịt trâu gác bếp chấm chẩm chéo Tây Bắc": (
        "Smoked Mountain Buffalo Jerky with Cham Cheo Dip",
        "Spicy hardwood-smoked wild buffalo meat served with traditional mountain herb and wild pepper dip.",
    ),
    "Thịt ba chỉ rang cháy cạnh thơm lừng": (
        "Caramelized Crispy Pork Belly Slices",
        "Thinly sliced pork belly browned in a hot skillet with caramelized fish sauce and green onions.",
    ),
    "Thịt hấp chấm mắm tôm sả ớt": (
        "Steamed Pork Belly with Lemongrass Shrimp Paste",
        "Tender steamed pork belly slices paired with spicy lemongrass fermented shrimp paste.",
    ),
    "Rựa mận béo ngậy thơm riềng mẻ": (
        "Aromatic Galangal & Fermented Rice Braised Meat",
        "Slow-simmered rich stew infused with aromatic galangal, fermented rice broth, and shrimp paste.",
    ),
    "Thịt chó chặt lá mơ củ sả": (
        "Traditional Braised Meat with Lemongrass & Pepperleaf",
        "Classic rural specialty served with fresh pungent pepperleaves and fragrant lemongrass.",
    ),
    "Dồi nướng than hoa thơm lừng giòn bì": (
        "Charcoal-Grilled Herb Sausage with Crispy Skin",
        "Smoky grilled pork sausage infused with mountain herbs and roasted peanuts.",
    ),
    "Đậu phụ lướt ván giòn rụm chấm mắm tôm": (
        "Crispy Silken Fried Tofu with Shrimp Paste",
        "Golden fried tofu puffs with silken interior, served with tangy lime-chili shrimp paste.",
    ),
    "Xôi ngũ sắc Tây Bắc dẻo thơm": (
        "Northwestern Five-Color Glutinous Rice",
        "Steamed sticky rice naturally colored with mountain forest leaves, symbolizing harmony.",
    ),
    "Lợn bản nướng mắc khén hạt dổi": (
        "Roasted Wild Pork with Mac Khen & Doi Forest Peppers",
        "Succulent marinated native pork grilled with wild mountain forest peppers and fragrant spices.",
    ),
    "Thắng cố ngựa niêu đất thơm nồng": (
        "Traditional Northwestern Horse Meat Claypot Stew",
        "Authentic mountain ethnic stew simmered with horse meat and wild Himalayan herbs.",
    ),

    # --- CHẢ CÁ LÃ VỌNG ---
    "Chả cá lăng nướng giảo thì là hành hoa": (
        "La Vọng Sizzling Catfish with Fresh Dill & Scallions",
        "Marinated turmeric catfish chunks sizzling in table griddle with fresh dill, scallions, and shrimp paste.",
    ),
    "Canh cá lăng nấu dọc mùng thì là": (
        "Sour Catfish Soup with Elephant Ear Stem & Dill",
        "Tangy tomato and tamarind broth cooked with fresh catfish, spongy elephant ear stems, and fresh dill.",
    ),
    "Lẩu đầu cá lăng măng chua cay": (
        "Catfish Head Hotpot with Sour Bamboo Shoots",
        "Savory sour and spicy hotpot with rich catfish head broth, pickled bamboo, and fresh water dropwort.",
    ),

    # --- MÓN THÁI ---
    "Pad Thai tôm tươi xào trứng sợi dai": (
        "Classic Pad Thai with Fresh Shrimp & Egg",
        "Stir-fried rice noodles in tangy tamarind sauce with sweet prawns, scrambled egg, bean sprouts, and peanuts.",
    ),
    "Gỏi đu đủ tôm khô Som Tum cay nồng": (
        "Spicy & Sour Som Tum Green Papaya Salad",
        "Shredded green papaya pounded with dried shrimp, bird's eye chilies, lime juice, and roasted peanuts.",
    ),
    "Cơm chiên trái dứa hải sản kiểu Thái": (
        "Thai Pineapple Fried Rice with Seafood",
        "Fragrant jasmine fried rice tossed with juicy pineapple chunks, shrimp, squid, and yellow curry powder.",
    ),

    # --- DIMSUM TRUNG HOA ---
    "Há cảo tôm tươi hấp xửng tre": (
        "Steamed Crystal Shrimp Dumplings (Har Gow)",
        "Translucent steamed dumplings filled with sweet whole tiger shrimp, served in bamboo steamer.",
    ),
    "Xíu mại thịt heo trứng cút thơm bùi": (
        "Steamed Pork & Quail Egg Siu Mai Dumplings",
        "Tender open-topped steamed pork dumplings topped with a delicate boiled quail egg.",
    ),
    "Chân gà hấp tàu xì Hong Kong đậm đà": (
        "Hong Kong Braised Chicken Feet in Black Bean Sauce",
        "Melt-in-your-mouth braised chicken feet stewed in aromatic savory fermented black bean sauce.",
    ),
    "Mì vằn thắn sủi cảo xá xíu tôm tươi": (
        "Wonton & Dumpling Egg Noodle Soup with BBQ Pork & Fresh Shrimp",
        "Chewy egg noodles in clear savory broth topped with handmade pork wontons, plump shrimp dumplings, and savory char siu BBQ pork.",
    ),

    # --- NHÀ HÀNG VIỆT ---
    "Canh cua đồng mồng tơi mướp hương": (
        "Freshwater Crab Soup with Malabar Spinach & Luffa",
        "Refreshing rustic summer soup made from pure freshwater crab broth, tender greens, and fragrant luffa.",
    ),
    "Cá thu sốt cà chua thì là": (
        "Pan-Seared Mackerel in Fresh Tomato & Dill Sauce",
        "Golden pan-seared mackerel steak simmered in sweet tangy fresh tomato sauce and aromatic dill.",
    ),
    "Sườn non heo rim mắm tỏi đậm đà": (
        "Caramelized Baby Pork Ribs in Garlic Fish Sauce",
        "Tender baby pork ribs caramelized in savory garlic fish sauce with rich golden glaze.",
    ),
    "Canh khổ qua nhồi thịt băm thanh mát": (
        "Stuffed Bitter Melon Soup with Minced Pork",
        "Nourishing clear broth with bitter melon rounds stuffed with seasoned minced pork and wood-ear mushrooms.",
    ),
    "Canh ngao nấu chua thì là thanh mát": (
        "Sour Clam Soup with Pineapple, Tomato & Dill",
        "Light and refreshing sour soup with sweet clams, pineapple, fresh tomatoes, and dill.",
    ),
    "Canh chua thịt băm nấu dứa giá đỗ": (
        "Minced Pork Sour Soup with Pineapple & Bean Sprouts",
        "Home-style sweet and sour clear soup with minced pork, pineapple chunks, fresh bean sprouts, and scallions.",
    ),
    "Rau muống xào tỏi Lý Sơn giòn xanh": (
        "Crispy Stir-fried Morning Glory with Ly Son Garlic",
        "Vibrant green water spinach flash-sautéed with aromatic crunchy Ly Son garlic cloves.",
    ),
}


# ---------------------------------------------------------------------------
# 2. MÔ TẢ PHONG CÁCH ẨM THỰC TIẾNG ANH CHO QUÁN ĂN (THEME_DESCRIPTIONS_EN)
# ---------------------------------------------------------------------------
THEME_DESCRIPTIONS_EN: Dict[str, str] = {
    "pho": "Authentic Hanoi dining spot specializing in traditional Vietnamese pho noodle soup with rich, aromatic slow-simmered bone broth and tender beef or free-range chicken.",
    "bun_cha": "Classic Hanoi eatery famous for charcoal-grilled pork patties and belly served with fresh rice vermicelli, seasonal herbs, and tangy dipping sauce.",
    "bun_dau": "Popular street food destination renowned for traditional Bun Dau platters featuring crispy golden fried tofu, boiled pork, and savory dipping sauce.",
    "bun_bo": "Specialty dining venue offering fiery Hue-style beef noodle soup infused with lemongrass, shrimp paste aroma, tender beef shank, and rich savory broth.",
    "bun_ca": "Renowned local fish noodle restaurant serving sweet simmered fish broth with crispy golden fish fillets, sour bamboo shoots, and fresh greens.",
    "bun_rieu": "Traditional northern dining spot serving tangy freshwater crab paste noodle soup with fresh tomatoes, crispy pork rinds, and aromatic herbs.",
    "bun_tron_pho_tron": "Trendy eatery featuring refreshing sweet-sour tossed noodles and dry pho bowls with roasted peanuts, crispy shallots, and tender meats.",
    "com_tam": "Authentic Saigon-style broken rice restaurant featuring charcoal-grilled marinated pork chops, shredded pork skin, steamed egg meatloaf, and scallion oil.",
    "com_ga": "Specialty poultry restaurant serving fragrant turmeric chicken rice, crispy skin deep-fried chicken, and sweet-sour shredded chicken salad.",
    "com_nieu": "Traditional Vietnamese restaurant serving crispy double-crusted claypot rice accompanied by caramelized braised fish, savory meats, and homestyle soups.",
    "com_binh_dan": "Cozy neighborhood rice eatery offering comforting daily home-style Vietnamese dishes with warm jasmine rice and flavorful seasonal stir-fries.",
    "xoi": "Beloved breakfast and late-night spot serving fragrant steamed sticky rice topped with savory braised meats, mung bean paste, and golden shallots.",
    "chao": "Comforting congee parlor serving silky smooth slow-cooked rice porridge paired with crispy crullers, tender meats, and nutritious herbs.",
    "banh_mi": "Famous bakery and sandwich counter serving crispy Vietnamese baguettes stuffed with rich house-made pate, savory cold cuts, pickled daikon, and fresh cilantro.",
    "banh_cuon": "Traditional culinary spot specializing in paper-thin steamed rice crêpes rolled with minced pork and wood-ear mushrooms, served with warm dipping broth.",
    "banh_xeo": "Vibrant dining spot serving crispy giant Vietnamese sizzling turmeric crêpes and mini coconut shrimp pancakes wrapped in abundant garden greens.",
    "nem_nuong": "Flavorful grilled roll destination offering savory charcoal-grilled pork skewers rolled in rice paper with crispy crackers, mango, and warm peanut sauce.",
    "oc_hai_san": "Lively local seafood dining venue specializing in fresh sea snails, buttery garlic sautéed shellfish, and sweet steamed clams.",
    "lau_nuong": "Popular gathering venue offering tabletop sizzling BBQ griddles and flavorful simmering hotpot broths, ideal for group and family get-togethers.",
    "de": "Specialty mountain goat dining house offering authentic goat delicacies including charcoal-grilled goat meat, lime-cured goat salad, and herbal goat hotpot.",
    "vit_ngan": "Specialty duck house renowned for crispy garlic-seared muscovy duck, charcoal-roasted grass duck with clausena leaves, and sour bamboo duck noodle soup.",
    "ga_chick": "Countryside chicken restaurant serving sweet free-range chicken boiled with lime leaves, jar-roasted chicken with scorched sticky rice, and fish sauce fried chicken.",
    "thit_cho": "Traditional rustic dining venue serving authentic regional meat specialties seasoned with aromatic galangal, fermented rice, and lemongrass.",
    "chay": "Serene vegetarian sanctuary offering nourishing plant-based Vietnamese dishes, delicate mushroom hotpots, and wholesome vegan noodle soups.",
    "sushi_nhat": "Authentic Japanese dining destination offering pristine fresh sashimi, hand-pressed nigiri sushi, crispy tempura, and hot udon noodle bowls.",
    "han_quoc_my_cay": "Vibrant Korean casual restaurant serving fiery multi-level spicy ramen, cheesy tokbokki rice cakes, and crispy fried kimbap.",
    "fast_food_pizza": "Modern fast-casual eatery serving hand-tossed cheesy mozzarella pizzas, juicy double beef cheeseburgers, and crispy seasoned chicken.",
    "cafe": "Inviting Vietnamese coffee house serving bold slow-drip robusta, velvety salted cream coffee, traditional iced milk coffee, and comforting snacks.",
    "tra_sua": "Popular modern tea house offering freshly brewed boba milk teas, brown sugar pearl creations, golden lotus oolong, and refreshing fruit infusions.",
    "che_trang_mieng": "Sweet dessert parlor offering traditional Vietnamese sweet soups (che), silky tofu pudding with ginger syrup, and tropical fruit yogurts.",
    "banh_trang_an_vat": "Lively snack bar famous for Dalat-style grilled rice paper pizzas, butter-rolled rice papers, and sweet-tangy tamarind quail eggs.",
    "bia_nhau": "Bustling Vietnamese beer garden offering chilled draught beers paired with savory wok-tossed beef, grilled dried squid, and local pub appetizers.",
    "co_bat_trang_truyen_thong": "Heritage dining venue preserving centuries-old Bat Trang village banquet cuisine, featuring traditional squid bamboo shoot soup and festive feast dishes.",
    "tay_bac": "Mountain specialty restaurant bringing authentic Northwestern highland flavors with smoked buffalo jerky, forest pepper roast pork, and herbal hotpots.",
    "cha_ca_la_vong": "Heritage Hanoi specialty restaurant celebrating La Vong turmeric catfish sizzling with fragrant fresh dill, scallions, and savory shrimp paste.",
    "thai": "Authentic Thai bistro serving zesty Tom Yum hotpot, classic Pad Thai with sweet shrimp, spicy green papaya salad, and pineapple fried rice.",
    "dimsum_trung_hoa": "Traditional Cantonese dim sum tea house serving handcrafted steamed crystal shrimp dumplings (Har Gow), savory Siu Mai, and braised chicken feet.",
    "nha_hang_viet": "Charming Vietnamese family restaurant celebrating comforting family-style meals with freshwater crab soup, caramelized fish, and fragrant garlic greens.",
}


def get_dish_translation(name: str) -> Tuple[str, str]:
    """Tra cứu bản dịch tiếng Anh cho tên món ăn. Fallback an toàn nếu chưa có trong catalog."""
    trimmed = name.strip()
    if trimmed in DISH_TRANSLATIONS:
        return DISH_TRANSLATIONS[trimmed]

    # Heuristic fallback dựa trên từ khóa nếu là món biến thể
    low = trimmed.lower()
    if "phở bò" in low:
        return ("Traditional Beef Pho", "Fragrant Vietnamese flat rice noodle soup served with tender beef slices in savory bone broth.")
    elif "phở gà" in low:
        return ("Classic Chicken Pho", "Delicate rice noodle soup with tender chicken slices in clear aromatic broth.")
    elif "bún chả" in low:
        return ("Hanoi Grilled Pork Vermicelli", "Smoky grilled pork served with fresh rice noodles, herbs, and sweet-savory dipping sauce.")
    elif "bún bò" in low:
        return ("Spicy Hue Beef Noodle Soup", "Spicy lemongrass-infused beef noodle soup from central Vietnam.")
    elif "cơm tấm" in low:
        return ("Saigon Broken Rice", "Steamed broken rice served with savory grilled meat and pickled vegetables.")
    elif "bánh mì" in low:
        return ("Vietnamese Baguette", "Crispy baguette packed with savory fillings, fresh cucumber, and herbs.")
    elif "bún đậu" in low:
        return ("Tofu & Rice Vermicelli Platter", "Crispy fried tofu and rice vermicelli served with dipping sauce and fresh herbs.")
    elif "lẩu" in low:
        return ("Traditional Hotpot", "Simmering flavorful broth served with fresh meats, seafood, and seasonal greens.")
    elif "cháo" in low:
        return ("Rice Congee", "Warm comforting rice porridge served with savory meats and fresh scallions.")
    elif "cà phê" in low or "cafe" in low:
        return ("Vietnamese Coffee", "Rich and aromatic traditional Vietnamese coffee.")
    elif "trà sữa" in low:
        return ("Milk Tea with Pearls", "Creamy brewed milk tea with chewy tapioca pearls.")
    elif "chay" in low:
        return ("Vegetarian Specialty", "Wholesome plant-based dish made with natural ingredients.")
    
    # Fallback cuối cùng: giữ tên gốc tiếng Việt và cung cấp mô tả ẩm thực tổng quát
    return (trimmed, "Authentic Vietnamese culinary specialty crafted with fresh local ingredients.")


def get_restaurant_description_en(theme: str, rest_name: str) -> str:
    """Trả về mô tả tiếng Anh chuẩn F&B theo phong cách ẩm thực của quán ăn."""
    if theme in THEME_DESCRIPTIONS_EN:
        return THEME_DESCRIPTIONS_EN[theme]
    return "Authentic local dining spot in Gia Lam, Hanoi, offering flavorful Vietnamese cuisine with warm hospitality."
