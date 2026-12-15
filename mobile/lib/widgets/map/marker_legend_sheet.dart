import 'package:flutter/material.dart';
import '../../theme/app_typography.dart';
import '../../theme/app_colors.dart';
import '../../utils/display_format.dart';
import '../app_animations.dart';
import 'google_maps_pin.dart';

void showMarkerLegendBottomSheet(BuildContext context) {
  final legends = <({String label, CuisineKind kind, Color color, bool isSponsor, bool isSelected, bool isOpen})>[
    for (final kind in kCuisineLegendOrder)
      (
        label: DisplayFormat.categoryLabel(kCuisineSpecs[kind]!.label),
        kind: kind,
        color: kCuisineSpecs[kind]!.color,
        isSponsor: false,
        isSelected: false,
        isOpen: true,
      ),
    (
      label: 'Quán nổi bật (Tài trợ)',
      kind: CuisineKind.general,
      color: GoogleMapsPinWidget.kSponsorPinColor,
      isSponsor: true,
      isSelected: false,
      isOpen: true,
    ),
    (
      label: 'Quán đang đóng cửa',
      kind: CuisineKind.general,
      color: GoogleMapsPinWidget.kClosedPinColor,
      isSponsor: false,
      isSelected: false,
      isOpen: false,
    ),
    (
      label: 'Địa điểm đang chọn',
      kind: CuisineKind.general,
      color: GoogleMapsPinWidget.kSelectedPinColor,
      isSponsor: false,
      isSelected: true,
      isOpen: true,
    ),
  ];

  showEditorialSheet<void>(
    context: context,
    backgroundColor: kSurfaceWhite,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
    ),
    builder: (ctx) {
      return SafeArea(
        child: EditorialSheetEntrance(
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
                        const Icon(Icons.map_outlined, color: kTextDark, size: 22),
                        const SizedBox(width: 8),
                        Text(
                          'Chú thích biểu tượng bản đồ',
                          style: appFont(
                            fontSize: 16,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                          ),
                        ),
                      ],
                    ),
                    PressableScale(
                      scale: 0.92,
                      child: IconButton(
                        icon: const Icon(Icons.close_rounded, size: 20, color: kTextSecondary),
                        onPressed: () => Navigator.pop(ctx),
                        padding: EdgeInsets.zero,
                        constraints: const BoxConstraints(),
                      ),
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

                      final row = Row(
                        children: [
                          GoogleMapsPinWidget(
                            pinColor: item.color,
                            kind: item.kind,
                            isSelected: item.isSelected,
                            isSponsor: item.isSponsor,
                            isOpen: item.isOpen,
                            width: item.isSelected ? 28 : 24,
                            height: item.isSelected ? 35 : 30,
                          ),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Text(
                              item.label,
                              style: appFont(
                                fontSize: 14,
                                fontWeight: FontWeight.w600,
                                color: kTextDark,
                              ),
                            ),
                          ),
                        ],
                      );
                      if (i < 8) {
                        return StaggeredFadeSlide(index: i, child: row);
                      }
                      return row;
                    },
                  ),
                ),
              ],
            ),
          ),
        ),
      );
    },
  );
}
