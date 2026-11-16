import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../l10n/app_language.dart';
import '../../utils/display_format.dart';
import 'google_maps_pin.dart';

void showMarkerLegendBottomSheet(BuildContext context) {
  final legends = [
    {'label': DisplayFormat.categoryLabel('Phở, Bún & Món nước'), 'icon': Icons.ramen_dining, 'color': const Color(0xFFE65100)},
    {'label': DisplayFormat.categoryLabel('Cơm & Xôi'), 'icon': Icons.rice_bowl, 'color': const Color(0xFFEF6C00)},
    {'label': DisplayFormat.categoryLabel('Lẩu & Nướng'), 'icon': Icons.outdoor_grill, 'color': const Color(0xFFD32F2F)},
    {'label': DisplayFormat.categoryLabel('Bánh truyền thống & Món cuốn'), 'icon': Icons.lunch_dining, 'color': const Color(0xFFF57C00)},
    {'label': DisplayFormat.categoryLabel('Ốc & Quán lai rai'), 'icon': Icons.sports_bar, 'color': const Color(0xFF0097A7)},
    {'label': DisplayFormat.categoryLabel('Ẩm thực Chay & Thực dưỡng'), 'icon': Icons.eco, 'color': const Color(0xFF1E8E3E)},
    {'label': DisplayFormat.categoryLabel('Chè & Tráng miệng'), 'icon': Icons.icecream, 'color': const Color(0xFFD81B60)},
    {'label': DisplayFormat.categoryLabel('Cà phê & Thức uống giải khát'), 'icon': Icons.local_cafe, 'color': const Color(0xFF795548)},
    {'label': DisplayFormat.categoryLabel('Bánh mì'), 'icon': Icons.bakery_dining, 'color': const Color(0xFFE65100)},
    {'label': DisplayFormat.categoryLabel('Đồ ăn vặt'), 'icon': Icons.fastfood, 'color': const Color(0xFFFA7B17)},
    {'label': tr('legend_sponsor_place'), 'icon': Icons.star, 'color': const Color(0xFFF59E0B), 'isSponsor': true},
    {'label': tr('legend_selected_place'), 'icon': Icons.restaurant, 'color': const Color(0xFFEA4335), 'isPin': true},
  ];

  showModalBottomSheet(
    context: context,
    backgroundColor: Colors.white,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
    ),
    builder: (ctx) {
      return SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.info_outline, color: Color(0xFF0F766E), size: 22),
                      const SizedBox(width: 8),
                      Text(
                        tr('legend_modal_title'),
                        style: GoogleFonts.nunito(
                          fontSize: 16.5,
                          fontWeight: FontWeight.w800,
                          color: const Color(0xFF1E293B),
                        ),
                      ),
                    ],
                  ),
                  IconButton(
                    icon: const Icon(Icons.close_rounded, size: 20, color: Color(0xFF64748B)),
                    onPressed: () => Navigator.pop(ctx),
                    padding: EdgeInsets.zero,
                    constraints: const BoxConstraints(),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Flexible(
                child: ListView.separated(
                  shrinkWrap: true,
                  itemCount: legends.length,
                  separatorBuilder: (_, __) => const SizedBox(height: 8),
                  itemBuilder: (context, i) {
                    final item = legends[i];
                    final color = item['color'] as Color;
                    final icon = item['icon'] as IconData;
                    final label = item['label'] as String;
                    final isSponsor = item['isSponsor'] == true;
                    final isPin = item['isPin'] == true;

                    return Row(
                      children: [
                        GoogleMapsPinWidget(
                          pinColor: color,
                          icon: icon,
                          isSelected: isPin,
                          isSponsor: isSponsor,
                          width: isPin ? 28 : 24,
                          height: isPin ? 35 : 30,
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Text(
                            label,
                            style: GoogleFonts.nunito(
                              fontSize: 13.5,
                              fontWeight: FontWeight.w600,
                              color: const Color(0xFF334155),
                            ),
                          ),
                        ),
                      ],
                    );
                  },
                ),
              ),
            ],
          ),
        ),
      );
    },
  );
}
