-- ============================================================================
-- KỊCH BẢN SQL: TẠO BẢNG CONTEXT_RULES & CẬP NHẬT TAGS CHUẨN HÓA CHO DISHES
-- Phục vụ cho bộ não gợi ý Context-Aware Recommender System (CARS) Tuần 7
-- ============================================================================

-- 1. TẠO BẢNG MA TRẬN LUẬT NGỮ CẢNH (context_rules)
CREATE TABLE IF NOT EXISTS public.context_rules (
    id SERIAL PRIMARY KEY,
    rule_code VARCHAR(100) UNIQUE NOT NULL,
    rule_name VARCHAR(255) NOT NULL,
    weather_condition VARCHAR(100) NOT NULL,
    min_temp DOUBLE PRECISION NOT NULL,
    max_temp DOUBLE PRECISION NOT NULL,
    meal_period VARCHAR(100) NOT NULL,
    suggested_tags TEXT[] NOT NULL DEFAULT '{}'::TEXT[],
    suggested_categories VARCHAR(255),
    user_intent TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_context_rules_temp ON public.context_rules(min_temp, max_temp);
CREATE INDEX IF NOT EXISTS ix_context_rules_tags ON public.context_rules USING GIN (suggested_tags);

-- 2. NẠP 16 LUẬT NGỮ CẢNH VÀO BẢNG context_rules
INSERT INTO public.context_rules (rule_code, rule_name, weather_condition, min_temp, max_temp, meal_period, suggested_tags, suggested_categories, user_intent)
VALUES
('RULE_01_RET_DAM_MUA_TRUA_TOI', 'Rét đậm mưa gió bữa Trưa / Tối', 'Mưa rào / Mưa phùn / Rét buốt', 5.0, 14.0, 'Bữa trưa, Bữa tối', ARRAY['nóng', 'lẩu', 'cay', 'ấm bụng', 'mùa đông', 'đậm đà']::TEXT[], 'Lẩu & Nướng, Phở & Bún', 'Người dùng muốn ăn món nóng hổi, xì xụp ấm người, bù năng lượng và xua tan giá rét buốt mùa đông.'),
('RULE_02_RET_DAM_SANG_SOM', 'Sáng sớm mùa đông rét buốt', 'Trời lạnh khô / Sương mù / Gió bấc', 6.0, 15.0, 'Bữa sáng', ARRAY['nóng', 'nước', 'ấm bụng', 'bình dân', 'mùa đông']::TEXT[], 'Phở, Bún & Món nước, Cơm & Xôi', 'Cần một bát phở/bún bò/cháo nóng hổi hoặc gói xôi ấm tay để khởi đầu ngày mới ấm bụng, nhanh gọn.'),
('RULE_03_LANH_KHO_TRUA_CONG_SO', 'Trưa đông hanh khô no bụng', 'Trời nhiều mây / Hanh khô se lạnh', 14.0, 19.0, 'Bữa trưa', ARRAY['nóng', 'đậm đà', 'no lâu', 'bình dân', 'mùa đông']::TEXT[], 'Cơm & Xôi, Phở, Bún & Món nước', 'Nhu cầu nạp năng lượng chắc dạ cho buổi chiều làm việc: cơm niêu, cơm sườn đậm sốt hoặc bún bò Huế.'),
('RULE_04_LANH_TOI_LAI_RAI', 'Tối se lạnh tụ tập nướng lẩu', 'Gió mùa đông bắc / Se lạnh', 13.0, 19.0, 'Bữa tối, Đêm', ARRAY['nóng', 'nướng', 'lai rai', 'cay', 'ấm bụng']::TEXT[], 'Lẩu & Nướng, Ốc & Quán lai rai', 'Hẹn bạn bè ăn đồ nướng chảo bơ, ốc xào cay nóng, lai rai ngắm phố phường mùa đông.'),
('RULE_05_NOM_AM_MUA_XUAN_SANG', 'Sáng xuân mưa phùn nồm ẩm', 'Mưa phùn / Nồm ẩm / Độ ẩm cao', 18.0, 24.0, 'Bữa sáng', ARRAY['nóng', 'nước', 'thanh đạm', 'bình dân', 'mùa xuân']::TEXT[], 'Phở, Bún & Món nước, Bánh mì', 'Thời tiết dấp dính, người ẩm mệt, cần bát bún riêu thanh mát, bún thang hoặc bánh cuốn nóng dễ nuốt.'),
('RULE_06_NOM_AM_TRUA_GIAI_NGAY', 'Trưa nồm ẩm giải ngấy', 'Ẩm ướt / Trời âm u nồm', 20.0, 25.0, 'Bữa trưa', ARRAY['chua cay', 'thanh đạm', 'cuốn', 'mùa xuân']::TEXT[], 'Bánh truyền thống & Món cuốn, Phở, Bún & Món nước', 'Miệng đắng và chán ngấy dầu mỡ, ưu tiên món cuốn thanh đạm, bún đậu chua ngọt hoặc canh chua.'),
('RULE_07_MAT_ME_DE_CHIU_SANG', 'Sáng mùa thu mát mẻ khoan khoái', 'Trời mát / Nắng nhẹ / Dễ chịu', 20.0, 26.0, 'Bữa sáng', ARRAY['nước', 'thanh đạm', 'bình dân', 'quanh năm']::TEXT[], 'Phở, Bún & Món nước, Cà phê & Thức uống giải khát', 'Tâm trạng thảnh thơi, ăn bát phở gà thanh tao rồi nhâm nhi tách cà phê ngắm phố sáng.'),
('RULE_08_MAT_ME_CHIEU_XE_AN_VAT', 'Chiều thu se lạnh ăn vặt xế chiều', 'Trời mát / Gió hiu hiu / Nắng vàng hanh', 20.0, 26.0, 'Bữa xế', ARRAY['ăn vặt', 'ấm', 'bình dân', 'ngọt', 'mùa thu']::TEXT[], 'Đồ ăn vặt, Chè & Tráng miệng', 'Sinh viên, dân văn phòng xế chiều đói bụng: bánh tráng nướng, tào phớ cốt dừa, nem rán nóng giòn.'),
('RULE_09_NANG_NONG_TRUA_HE_OI_BUC', 'Trưa hè nắng gắt oi ả (>33°C)', 'Nắng gắt / Nắng nóng cực độ / Nắng chói', 32.0, 42.0, 'Bữa trưa', ARRAY['thanh đạm', 'giải nhiệt', 'chua cay', 'bình dân', 'mùa hè']::TEXT[], 'Phở, Bún & Món nước, Cơm & Xôi', 'Trời nóng bức không muốn ăn đồ nhiều dầu hay quá nóng; thèm bún riêu cua thanh mát, bún chả hoặc cơm canh chua giải nhiệt.'),
('RULE_10_NANG_NONG_CHIEU_GIAI_KHAT', 'Xế chiều hè nóng cần giải khát', 'Nắng nóng kéo dài / Oi ả', 31.0, 40.0, 'Bữa xế', ARRAY['lạnh', 'giải nhiệt', 'ngọt', 'ăn vặt', 'mùa hè']::TEXT[], 'Cà phê & Thức uống giải khát, Chè & Tráng miệng', 'Mất nước, háo khát: tìm trà sen vàng, trà sữa nhiều đá, chè bưởi cốt dừa lạnh mát lịm sảng khoái.'),
('RULE_11_MUA_RAO_HE_CHIEU_TOI', 'Mưa rào dông chiều hè bất chợt', 'Mưa dông / Sấm chớp / Mưa to gió lớn', 25.0, 31.0, 'Bữa tối', ARRAY['nóng', 'đậm đà', 'nước', 'no lâu', 'ấm bụng']::TEXT[], 'Phở, Bún & Món nước, Cơm & Xôi', 'Mưa dông làm trời mát dịu đột ngột, thèm ăn bát mì cay, bún cá rô chiên giòn thơm hoặc cơm thố nóng hổi.'),
('RULE_12_OI_BUC_DEM_HE_LAI_RAI', 'Tối đêm hè oi bức nhậu lai rai', 'Oi bức về đêm / Nóng ẩm', 28.0, 35.0, 'Bữa tối, Đêm', ARRAY['thanh đạm', 'lai rai', 'lạnh', 'giải nhiệt']::TEXT[], 'Ốc & Quán lai rai, Cà phê & Thức uống giải khát', 'Ngồi quán vỉa hè gió lộng ăn ốc luộc chấm mắm gừng lá chanh, uống nước mía/bia giải nhiệt đêm hè.'),
('RULE_13_HANH_KHO_TRUA_THU', 'Trưa thu hanh vàng cấp nước', 'Nắng hanh / Độ ẩm thấp / Khô ráo', 23.0, 29.0, 'Bữa trưa', ARRAY['nước', 'thanh đạm', 'no lâu', 'quanh năm']::TEXT[], 'Phở, Bún & Món nước, Cơm & Xôi', 'Cổ họng khô ráp do hanh hao, muốn ăn bún mọc dọc mùng nhiều nước dùng ngọt thanh hoặc cơm canh cua mồng tơi.'),
('RULE_14_DEM_KHUYA_DOI_BUNG', 'Đêm khuya đói bụng làm ấm người', 'Trời lạnh về đêm / Sương đêm', 14.0, 22.0, 'Đêm', ARRAY['nóng', 'nước', 'ấm bụng', 'bình dân', 'no lâu']::TEXT[], 'Phở, Bún & Món nước, Bánh mì', 'Cú đêm học bài/tăng ca: bát phở bò sốt vang nóng hổi hoặc bánh mì chảo bơ xèo xèo ấm dạ dày.'),
('RULE_15_CHAY_THANH_TINH_MUNG_1', 'Mùng một / Ngày rằm ẩm thực thanh tịnh', 'Thời tiết ôn hòa / Bất kỳ', 16.0, 32.0, 'Bữa sáng, Bữa trưa, Bữa tối', ARRAY['thanh đạm', 'bổ dưỡng', 'nước', 'quanh năm']::TEXT[], 'Ẩm thực Chay & Thực dưỡng', 'Ăn chay dưỡng tâm, thanh lọc cơ thể: phở nấm hương chay ngọt thanh, cơm niêu nấm kho tiêu hoặc nem chay.'),
('RULE_16_CUOI_TUAN_TU_TAP_TOI', 'Tối cuối tuần tụ tập bạn bè xôm tụ', 'Trời mát / Dễ chịu / Khô ráo', 18.0, 27.0, 'Bữa tối', ARRAY['nóng', 'nướng', 'lẩu', 'lai rai', 'đậm đà']::TEXT[], 'Lẩu & Nướng, Ốc & Quán lai rai', 'Cuối tuần xả hơi cùng gia đình, nhóm bạn thưởng thức set lẩu riêu cua bắp bò hoặc bò nướng tảng sốt me.')
ON CONFLICT (rule_code) DO UPDATE SET
    rule_name = EXCLUDED.rule_name,
    weather_condition = EXCLUDED.weather_condition,
    min_temp = EXCLUDED.min_temp,
    max_temp = EXCLUDED.max_temp,
    meal_period = EXCLUDED.meal_period,
    suggested_tags = EXCLUDED.suggested_tags,
    suggested_categories = EXCLUDED.suggested_categories,
    user_intent = EXCLUDED.user_intent;

-- 3. CẬP NHẬT TAGS CHUẨN HÓA CHO TỪNG MÓN ĂN (DISHES) TRONG DATABASE
-- Quán 159: Wallace Gia Lâm
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 545; -- Cơm gà xối mỡ giòn da hạt dẻo
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'ngọt', 'mùa đông']::TEXT[] WHERE id = 546; -- Cơm sườn nướng mật ong sốt BBQ
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 547; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 548; -- Cháo sườn sụn niêu đất quẩy giòn

-- Quán 160: Buffet lẩu chay Hali - Gia Lâm
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'lai rai', 'bổ dưỡng']::TEXT[] WHERE id = 549; -- Lẩu dê thuốc bắc niêu đất bổ dưỡng
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 550; -- Nầm heo nướng sốt me chua cay xèo xèo
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm']::TEXT[] WHERE id = 551; -- Dê tái chanh hoa chuối giòn bùi
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 552; -- Set Lẩu Thái Tomyum hải sản chua cay

-- Quán 161: Cơm Ngon Siba Thành Trung - Gia Lâm
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 553; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 554; -- Cơm đĩa sườn rim me chua ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 555; -- Cơm niêu bò sốt tiêu đen cháy cạnh
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 556; -- Cháo sườn sụn niêu đất quẩy giòn

-- Quán 162: Quán Ngon Cửu Việt
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 557; -- Cơm niêu bò sốt tiêu đen cháy cạnh
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 558; -- Cơm niêu cá bống kho tộ đậm đà
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'thanh đạm', 'béo ngậy', 'mùa thu']::TEXT[] WHERE id = 559; -- Xôi xéo mỡ hành ruốc nấm thơm bùi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 560; -- Cơm đĩa sườn rim me chua ngọt

-- Quán 163: Ốc Béo - Gia Lâm
UPDATE public.dishes SET tags = ARRAY['nóng', 'xào', 'béo ngậy', 'quanh năm', 'lai rai']::TEXT[] WHERE id = 561; -- Ốc hương xào bơ tỏi thơm nức mũi
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'lai rai']::TEXT[] WHERE id = 562; -- Ốc móng tay xào rau muống tỏi giòn
UPDATE public.dishes SET tags = ARRAY['nóng', 'xào', 'chua cay', 'đậm đà', 'ngọt']::TEXT[] WHERE id = 563; -- Cút lộn xào me chua ngọt đậm đà
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'ăn vặt']::TEXT[] WHERE id = 564; -- Nem chua rán Hà Nội giòn rụm

-- Quán 164: Dan Dan | Hong Kong BBQ Kitchen | Trâu Quỳ, Gia Lâm
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'cay', 'đậm đà', 'mùa đông']::TEXT[] WHERE id = 565; -- Bò tảng nướng sốt tiêu đen chảo bơ
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'thanh đạm', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 566; -- Lẩu nấm thiên nhiên dưỡng sinh thanh đạm
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'no lâu', 'lai rai']::TEXT[] WHERE id = 567; -- Lẩu riêu cua bắp bò sườn sụn tươi rói
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 568; -- Chả cá Lăng nướng than hoa thì là mắm tôm

-- Quán 165: Lẩu Nướng Mỹ Anh Trâu Quỳ
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 569; -- Chả cá Lăng nướng than hoa thì là mắm tôm
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 570; -- Set Lẩu Thái Tomyum hải sản chua cay
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'no lâu', 'lai rai']::TEXT[] WHERE id = 571; -- Lẩu riêu cua bắp bò sườn sụn tươi rói
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'thanh đạm', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 572; -- Lẩu nấm thiên nhiên dưỡng sinh thanh đạm

-- Quán 166: Nhà Hàng Năm Dê Ninh Bình - Cơ sở Gia Lâm
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm']::TEXT[] WHERE id = 573; -- Dê tái chanh hoa chuối giòn bùi
UPDATE public.dishes SET tags = ARRAY['nóng', 'xào', 'cay', 'béo ngậy', 'quanh năm']::TEXT[] WHERE id = 574; -- Dê xào lăn sả ớt nước cốt dừa
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'lai rai', 'bổ dưỡng']::TEXT[] WHERE id = 575; -- Lẩu dê thuốc bắc niêu đất bổ dưỡng
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 576; -- Cơm cháy sốt thịt dê Ninh Bình

-- Quán 167: Nhà hàng Hà Nướng
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'lai rai', 'bổ dưỡng']::TEXT[] WHERE id = 577; -- Lẩu dê thuốc bắc niêu đất bổ dưỡng
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 578; -- Chả cá Lăng nướng than hoa thì là mắm tôm
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm']::TEXT[] WHERE id = 579; -- Dê tái chanh hoa chuối giòn bùi
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'thanh đạm', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 580; -- Lẩu nấm thiên nhiên dưỡng sinh thanh đạm

-- Quán 168: Lâm Gia Quán
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'thanh đạm', 'béo ngậy', 'mùa thu']::TEXT[] WHERE id = 581; -- Xôi xéo mỡ hành ruốc nấm thơm bùi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 582; -- Cơm thố xá xíu lạp xưởng niêu gang
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 583; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 584; -- Cơm đĩa sườn rim me chua ngọt

-- Quán 169: Singresto Cháo Ếch Singapore Gia Lâm
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'cay', 'quanh năm', 'ấm bụng']::TEXT[] WHERE id = 585; -- Cháo ếch Singapore niêu đất cay nồng
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 586; -- Cháo sườn sụn niêu gang quẩy giòn
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân', 'ấm bụng']::TEXT[] WHERE id = 587; -- Cháo lòng heo hạt gạo hoa vàng

-- Quán 170: Vua ngan 39
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm']::TEXT[] WHERE id = 588; -- Ngan cháy tỏi thơm lừng giòn da
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 589; -- Bún ngan măng tiết nước dùng thanh ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'cay', 'quanh năm', 'ấm bụng']::TEXT[] WHERE id = 590; -- Ngan luộc chấm mắm gừng tỏi ớt

-- Quán 171: Anh Ba Quán ( Cá Kèo Miền Tây Nam Bộ )
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 591; -- Chả cá Lăng nướng than hoa thì là mắm tôm
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân']::TEXT[] WHERE id = 592; -- Bún cá rô đồng chiên giòn nước dùng chua thanh
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 593; -- Lẩu cá kèo lá giang chua cay Nam Bộ

-- Quán 172: Tiệm ăn Cúc Cù Cu
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 594; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'béo ngậy', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 595; -- Cơm tấm bì chả trứng ốp la
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 596; -- Cơm thố xá xíu lạp xưởng niêu gang
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 597; -- Cơm đĩa sườn rim me chua ngọt

-- Quán 173: Nhà hàng Hằng Nhiệm
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 598; -- Cháo sườn sụn niêu đất quẩy giòn
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'ngọt', 'mùa đông']::TEXT[] WHERE id = 599; -- Cơm sườn nướng mật ong sốt BBQ
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 600; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 601; -- Cơm niêu cá bống kho tộ đậm đà

-- Quán 174: Nhà Hàng Nguyên Vũ
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 602; -- Cơm niêu bò sốt tiêu đen cháy cạnh
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 603; -- Cơm niêu cá bống kho tộ đậm đà
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'thanh đạm', 'béo ngậy', 'mùa thu']::TEXT[] WHERE id = 604; -- Xôi xéo mỡ hành ruốc nấm thơm bùi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 605; -- Cơm đĩa sườn rim me chua ngọt

-- Quán 175: Tiệm Ăn Phở Cồ Gia Truyền
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân', 'lai rai']::TEXT[] WHERE id = 606; -- Bún ốc chuối đậu tía tô
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm']::TEXT[] WHERE id = 607; -- Phở bò tái lăn đặc biệt
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'mùa đông', 'bình dân']::TEXT[] WHERE id = 608; -- Bún chả nướng than hoa
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'cay', 'đậm đà', 'quanh năm']::TEXT[] WHERE id = 609; -- Bún đậu mắm tôm thập cẩm

-- Quán 176: Nhà hàng ABEO - Kiều Văn Thái
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 610; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 611; -- Cơm niêu cá bống kho tộ đậm đà
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 612; -- Cơm đĩa sườn rim me chua ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 613; -- Cơm thố xá xíu lạp xưởng niêu gang

-- Quán 177: Nhà Hàng Trúc Chỉ Vàng
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 614; -- Cơm niêu bò sốt tiêu đen cháy cạnh
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 615; -- Cơm gà xối mỡ giòn da hạt dẻo
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'ngọt', 'mùa đông']::TEXT[] WHERE id = 616; -- Cơm sườn nướng mật ong sốt BBQ
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'thanh đạm', 'béo ngậy', 'mùa thu']::TEXT[] WHERE id = 617; -- Xôi xéo mỡ hành ruốc nấm thơm bùi

-- Quán 178: Chicken BBQ Nông Nghiệp
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 618; -- Nầm heo nướng sốt me chua cay xèo xèo
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'no lâu', 'lai rai']::TEXT[] WHERE id = 619; -- Lẩu riêu cua bắp bò sườn sụn tươi rói
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 620; -- Set Lẩu Thái Tomyum hải sản chua cay
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'lai rai', 'bổ dưỡng']::TEXT[] WHERE id = 621; -- Lẩu dê thuốc bắc niêu đất bổ dưỡng

-- Quán 179: Nhà Hàng Kim Thủy Quán
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 622; -- Cơm niêu bò sốt tiêu đen cháy cạnh
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 623; -- Cơm gà xối mỡ giòn da hạt dẻo
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'ngọt', 'mùa đông']::TEXT[] WHERE id = 624; -- Cơm sườn nướng mật ong sốt BBQ
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'thanh đạm', 'béo ngậy', 'mùa thu']::TEXT[] WHERE id = 625; -- Xôi xéo mỡ hành ruốc nấm thơm bùi

-- Quán 180: Quán Ăn 1 Giá
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 626; -- Cơm thố xá xíu lạp xưởng niêu gang
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 627; -- Cơm rang dưa bò giòn hạt thơm lừng
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 628; -- Cơm niêu bò sốt tiêu đen cháy cạnh
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 629; -- Cơm gà xối mỡ giòn da hạt dẻo

-- Quán 181: Nhà hàng Niêu Đỏ - Gia Lâm, Hà Nội
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 630; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 631; -- Cơm đĩa sườn rim me chua ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'cay', 'quanh năm', 'ấm bụng']::TEXT[] WHERE id = 632; -- Cháo ếch Singapore niêu đất cay nồng
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'ngọt', 'mùa đông']::TEXT[] WHERE id = 633; -- Cơm sườn nướng mật ong sốt BBQ

-- Quán 182: Hiệp Huy - Đặc Sản Nem Nướng Nha Trang ⊂((・⊥・))⊃
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'mùa đông', 'ăn vặt', 'lai rai']::TEXT[] WHERE id = 634; -- Suất nem nướng Nha Trang cuốn bánh tráng
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'ngọt', 'quanh năm', 'bình dân']::TEXT[] WHERE id = 635; -- Ram bắp giòn rụm sốt tương ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'mùa đông', 'bình dân', 'lai rai']::TEXT[] WHERE id = 636; -- Bún trộn nem nướng rau sống thanh mát

-- Quán 183: Bếp Ú Gia Lâm
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 637; -- Cơm thố xá xíu lạp xưởng niêu gang
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 638; -- Cơm rang dưa bò giòn hạt thơm lừng
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 639; -- Cơm niêu bò sốt tiêu đen cháy cạnh
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 640; -- Cơm gà xối mỡ giòn da hạt dẻo

-- Quán 184: Quán Thu
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 641; -- Cơm gà xối mỡ giòn da hạt dẻo
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 642; -- Cơm đĩa sườn rim me chua ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'béo ngậy', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 643; -- Cơm tấm bì chả trứng ốp la
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 644; -- Cơm niêu bò sốt tiêu đen cháy cạnh

-- Quán 185: THỊT CHÓ ANH BÉO Chuyên thịt chó Tiểu Hổ
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'thanh đạm', 'béo ngậy', 'mùa thu']::TEXT[] WHERE id = 645; -- Xôi xéo mỡ hành ruốc nấm thơm bùi
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'cay', 'quanh năm', 'ấm bụng']::TEXT[] WHERE id = 646; -- Cháo ếch Singapore niêu đất cay nồng
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 647; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'ngọt', 'mùa đông']::TEXT[] WHERE id = 648; -- Cơm sườn nướng mật ong sốt BBQ

-- Quán 186: Lẩu Ếch Dũng Thuận Kiên Thành
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'lai rai', 'bổ dưỡng']::TEXT[] WHERE id = 649; -- Lẩu dê thuốc bắc niêu đất bổ dưỡng
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'no lâu', 'lai rai']::TEXT[] WHERE id = 650; -- Lẩu riêu cua bắp bò sườn sụn tươi rói
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'thanh đạm', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 651; -- Lẩu nấm thiên nhiên dưỡng sinh thanh đạm
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 652; -- Nầm heo nướng sốt me chua cay xèo xèo

-- Quán 187: nhà hàng Mộc Quán
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 653; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'béo ngậy', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 654; -- Cơm tấm bì chả trứng ốp la
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 655; -- Cơm thố xá xíu lạp xưởng niêu gang
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 656; -- Cơm đĩa sườn rim me chua ngọt

-- Quán 188: Nhà Hàng Kim Thanh
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 657; -- Cơm niêu bò sốt tiêu đen cháy cạnh
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 658; -- Cơm niêu cá bống kho tộ đậm đà
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'thanh đạm', 'béo ngậy', 'mùa thu']::TEXT[] WHERE id = 659; -- Xôi xéo mỡ hành ruốc nấm thơm bùi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 660; -- Cơm đĩa sườn rim me chua ngọt

-- Quán 189: Bún cá Thái đường G
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 661; -- Chả cá Lăng nướng than hoa thì là mắm tôm
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân']::TEXT[] WHERE id = 662; -- Bún cá rô đồng chiên giòn nước dùng chua thanh
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 663; -- Lẩu cá kèo lá giang chua cay Nam Bộ

-- Quán 190: Mỳ cay korea
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân']::TEXT[] WHERE id = 664; -- Bún cá rô đồng chiên giòn
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'cay', 'đậm đà', 'quanh năm']::TEXT[] WHERE id = 665; -- Bún đậu mắm tôm thập cẩm
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'cay', 'quanh năm', 'lai rai']::TEXT[] WHERE id = 666; -- Mì cay cấp độ Hàn Quốc hải sản
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'cay', 'đậm đà', 'quanh năm']::TEXT[] WHERE id = 667; -- Bún bò Huế gia truyền đậm đà

-- Quán 191: Ốc Liên - CN Trâu Quỳ, Gia Lâm, Hà Nội
UPDATE public.dishes SET tags = ARRAY['nóng', 'xào', 'béo ngậy', 'quanh năm', 'lai rai']::TEXT[] WHERE id = 668; -- Ốc hương xào bơ tỏi thơm nức mũi
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'lai rai']::TEXT[] WHERE id = 669; -- Ốc móng tay xào rau muống tỏi giòn
UPDATE public.dishes SET tags = ARRAY['nóng', 'xào', 'chua cay', 'đậm đà', 'ngọt']::TEXT[] WHERE id = 670; -- Cút lộn xào me chua ngọt đậm đà
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'ăn vặt']::TEXT[] WHERE id = 671; -- Nem chua rán Hà Nội giòn rụm

-- Quán 192: Báck 333 - Hải Sản Tươi Sống, BBQ - Hotpot
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'no lâu', 'lai rai']::TEXT[] WHERE id = 672; -- Lẩu riêu cua bắp bò sườn sụn tươi rói
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 673; -- Set Lẩu Thái Tomyum hải sản chua cay
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'ngọt', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 674; -- Gà đồi nướng mật ong hoa rừng làng cổ
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'thanh đạm', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 675; -- Lẩu nấm thiên nhiên dưỡng sinh thanh đạm

-- Quán 193: Kimbap Song Chi Trâu Quỳ
UPDATE public.dishes SET tags = ARRAY['nóng', 'xào', 'chua cay', 'đậm đà', 'ngọt']::TEXT[] WHERE id = 676; -- Cút lộn xào me chua ngọt đậm đà
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'béo ngậy', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 677; -- Pizza bò băm phô mai nướng củi
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'béo ngậy', 'mùa đông', 'bình dân']::TEXT[] WHERE id = 678; -- Bánh tráng nướng mỡ hành trứng cút
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'mùa đông', 'ăn vặt', 'lai rai']::TEXT[] WHERE id = 679; -- Nem nướng Nha Trang cuốn bánh tráng

-- Quán 194: Nem nướng nông nghiệp Hải Anh
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'mùa đông', 'ăn vặt', 'lai rai']::TEXT[] WHERE id = 680; -- Suất nem nướng Nha Trang cuốn bánh tráng
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'ngọt', 'quanh năm', 'bình dân']::TEXT[] WHERE id = 681; -- Ram bắp giòn rụm sốt tương ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'mùa đông', 'bình dân', 'lai rai']::TEXT[] WHERE id = 682; -- Bún trộn nem nướng rau sống thanh mát

-- Quán 195: 2 3 zô zô Lẩu Nướng
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 683; -- Set Lẩu Thái Tomyum hải sản chua cay
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'mùa đông', 'no lâu', 'lai rai']::TEXT[] WHERE id = 684; -- Lẩu riêu cua bắp bò sườn sụn tươi rói
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 685; -- Nầm heo nướng sốt me chua cay xèo xèo
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm']::TEXT[] WHERE id = 686; -- Dê tái chanh hoa chuối giòn bùi

-- Quán 196: Quán Bờm
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 688; -- Cơm đĩa sườn rim me chua ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 687; -- Cơm gà xối mỡ giòn da hạt dẻo
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'béo ngậy', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 689; -- Cơm tấm bì chả trứng ốp la
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 690; -- Cơm niêu bò sốt tiêu đen cháy cạnh

-- Quán 197: FiveStar Nông Nghiệp
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 691; -- Cơm rang dưa bò giòn hạt thơm lừng
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 692; -- Cháo sườn sụn niêu đất quẩy giòn
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 693; -- Cơm niêu bò sốt tiêu đen cháy cạnh
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 694; -- Cơm thố xá xíu lạp xưởng niêu gang

-- Quán 198: Nhà Hàng Gà Tươi Mạnh Hoạch 341 Ngô Xuân Quảng
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'thanh đạm', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 695; -- Gà hấp lá chanh da giòn thịt ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm']::TEXT[] WHERE id = 696; -- Gà chiên nước mắm thơm lừng giòn rụm
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 697; -- Lẩu gà lá é chua cay thơm nồng

-- Quán 199: Phở Trộn - Bún Trộn - Cơm Trộn Bảo An
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'cay', 'quanh năm', 'lai rai']::TEXT[] WHERE id = 698; -- Mì cay cấp độ Hàn Quốc hải sản
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm']::TEXT[] WHERE id = 699; -- Bánh canh ghẹ tôm tít dẻo dai
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm']::TEXT[] WHERE id = 700; -- Phở bò chín nạm gầu giòn
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'đậm đà', 'quanh năm']::TEXT[] WHERE id = 701; -- Mì vằn thắn xá xíu tôm tươi

-- Quán 200: Nhà Hàng Chay Cao Cấp Belotus
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 702; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 703; -- Cơm niêu cá bống kho tộ đậm đà
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 704; -- Cơm đĩa sườn rim me chua ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 705; -- Cơm thố xá xíu lạp xưởng niêu gang

-- Quán 201: Hồng Hạc Quán
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 706; -- Cơm thố xá xíu lạp xưởng niêu gang
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 707; -- Cơm rang dưa bò giòn hạt thơm lừng
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 708; -- Cơm niêu bò sốt tiêu đen cháy cạnh
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 709; -- Cơm gà xối mỡ giòn da hạt dẻo

-- Quán 202: Han cookki đồ ăn hàn quốc
UPDATE public.dishes SET tags = ARRAY['nóng', 'xào', 'béo ngậy', 'quanh năm', 'lai rai']::TEXT[] WHERE id = 710; -- Ốc hương xào bơ tỏi thơm nức mũi
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'lai rai']::TEXT[] WHERE id = 711; -- Ốc móng tay xào rau muống tỏi giòn
UPDATE public.dishes SET tags = ARRAY['nóng', 'xào', 'chua cay', 'đậm đà', 'ngọt']::TEXT[] WHERE id = 712; -- Cút lộn xào me chua ngọt đậm đà
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'ăn vặt']::TEXT[] WHERE id = 713; -- Nem chua rán Hà Nội giòn rụm

-- Quán 203: Bi Tào Phớ
UPDATE public.dishes SET tags = ARRAY['lạnh', 'mùa hè', 'bình dân', 'giải nhiệt']::TEXT[] WHERE id = 714; -- Cà phê muối biển béo ngậy kem cheese
UPDATE public.dishes SET tags = ARRAY['lạnh', 'ngọt', 'mùa hè', 'giải nhiệt', 'ăn vặt']::TEXT[] WHERE id = 715; -- Trà sữa trân châu đường đen hoàng gia
UPDATE public.dishes SET tags = ARRAY['lạnh', 'ngọt', 'béo ngậy', 'mùa hè', 'bình dân']::TEXT[] WHERE id = 716; -- Chè bưởi An Giang cốt dừa béo bùi
UPDATE public.dishes SET tags = ARRAY['nóng', 'ngọt', 'quanh năm', 'bình dân']::TEXT[] WHERE id = 717; -- Trà nhài chanh leo thanh lọc mát lạnh

-- Quán 204: Bún Cá Biển cơ sở 8 (01 Thành Trung - Gia Lâm - Hà Nội)
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'đậm đà', 'mùa đông', 'lai rai']::TEXT[] WHERE id = 718; -- Chả cá Lăng nướng than hoa thì là mắm tôm
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân']::TEXT[] WHERE id = 719; -- Bún cá rô đồng chiên giòn nước dùng chua thanh
UPDATE public.dishes SET tags = ARRAY['nóng', 'lẩu', 'cay', 'chua cay', 'mùa đông']::TEXT[] WHERE id = 720; -- Lẩu cá kèo lá giang chua cay Nam Bộ

-- Quán 205: Nem nướng Nha Trang Bà Tươi
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'mùa đông', 'ăn vặt', 'lai rai']::TEXT[] WHERE id = 721; -- Suất nem nướng Nha Trang cuốn bánh tráng
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'ngọt', 'quanh năm', 'bình dân']::TEXT[] WHERE id = 722; -- Ram bắp giòn rụm sốt tương ngọt
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'mùa đông', 'bình dân', 'lai rai']::TEXT[] WHERE id = 723; -- Bún trộn nem nướng rau sống thanh mát

-- Quán 206: Bánh xèo không dầu mỡ - Bếp An Nhiên
UPDATE public.dishes SET tags = ARRAY['nóng', 'nướng', 'cay', 'mùa đông', 'bình dân']::TEXT[] WHERE id = 724; -- Bánh mì que cay Hải Phòng nướng giòn
UPDATE public.dishes SET tags = ARRAY['nóng', 'nước', 'quanh năm', 'bình dân']::TEXT[] WHERE id = 725; -- Bánh mì pate chả thịt nguội giòn rụm
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm']::TEXT[] WHERE id = 726; -- Bánh xèo giòn rụm tôm nhảy miền Tây
UPDATE public.dishes SET tags = ARRAY['nóng', 'béo ngậy', 'quanh năm', 'bình dân']::TEXT[] WHERE id = 727; -- Bánh bao nhân thịt trứng cút nóng hổi

-- Quán 207: Ốc Thủy Mộc - Cơ Sở 2
UPDATE public.dishes SET tags = ARRAY['nóng', 'xào', 'béo ngậy', 'quanh năm', 'lai rai']::TEXT[] WHERE id = 728; -- Ốc hương xào bơ tỏi thơm nức mũi
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'lai rai']::TEXT[] WHERE id = 729; -- Ốc móng tay xào rau muống tỏi giòn
UPDATE public.dishes SET tags = ARRAY['nóng', 'xào', 'chua cay', 'đậm đà', 'ngọt']::TEXT[] WHERE id = 730; -- Cút lộn xào me chua ngọt đậm đà
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'ăn vặt']::TEXT[] WHERE id = 731; -- Nem chua rán Hà Nội giòn rụm

-- Quán 208: Bia Duy Hùng
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'thanh đạm', 'béo ngậy', 'mùa thu']::TEXT[] WHERE id = 732; -- Xôi xéo mỡ hành ruốc nấm thơm bùi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'đậm đà', 'quanh năm', 'no lâu']::TEXT[] WHERE id = 733; -- Cơm thố xá xíu lạp xưởng niêu gang
UPDATE public.dishes SET tags = ARRAY['nóng', 'chiên rán', 'quanh năm', 'bình dân', 'no lâu']::TEXT[] WHERE id = 734; -- Xôi chả mực giòn dai nóng hổi
UPDATE public.dishes SET tags = ARRAY['nóng', 'khô', 'chua cay', 'ngọt', 'quanh năm']::TEXT[] WHERE id = 735; -- Cơm đĩa sườn rim me chua ngọt

-- HOÀN TẤT NẠP DỮ LIỆU CONTEXT RULES & GẮN TAGS CHO MÓN ĂN
