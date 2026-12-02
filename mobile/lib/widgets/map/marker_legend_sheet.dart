import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../l10n/app_language.dart';
import '../../theme/app_colors.dart';
import '../../utils/display_format.dart';
import '../app_animations.dart';
import 'google_maps_pin.dart';

void showMarkerLegendBottomSheet(BuildContext context) {
  final legends = <({String label, CuisineKind kind, Color color, bool isSponsor, bool isSelected})>[
    for (final kind in kCuisineLegendOrder)
      (
        label: DisplayFormat.categoryLabel(kCuisineSpecs[kind]!.label),
        kind: kind,
        color: kCuisineSpecs[kind]!.color,
        isSponsor: false,
        isSelected: false,
      ),
    (
      label: tr('legend_sponsor_place'),
      kind: CuisineKind.general,
      color: GoogleMapsPinWidget.kSponsorPinColor,
      isSponsor: true,
      isSelected: false,
    ),
    (
      label: tr('legend_selected_place'),
      kind: CuisineKind.general,
      color: GoogleMapsPinWidget.kSelectedPinColor,
      isSponsor: false,
      isSelected: true,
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
                          tr('legend_modal_title'),
                          style: GoogleFonts.nunito(
                            fontSize: 16.5,
                            fontWeight: FontWeight.w800,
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
                            width: item.isSelected ? 28 : 24,
                            height: item.isSelected ? 35 : 30,
                          ),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Text(
                              item.label,
                              style: GoogleFonts.nunito(
                                fontSize: 13.5,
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
