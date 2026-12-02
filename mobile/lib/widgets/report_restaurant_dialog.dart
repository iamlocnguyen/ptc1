import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../theme/app_colors.dart';
import 'app_animations.dart';

class ReportTypeOption {
  final String code;
  final String labelKey;
  final IconData icon;

  const ReportTypeOption({
    required this.code,
    required this.labelKey,
    required this.icon,
  });
}

const List<ReportTypeOption> kReportTypeOptions = [
  ReportTypeOption(
    code: 'CLOSED',
    labelKey: 'report_type_closed',
    icon: Icons.storefront_outlined,
  ),
  ReportTypeOption(
    code: 'WRONG_INFO',
    labelKey: 'report_type_wrong_info',
    icon: Icons.edit_location_alt_outlined,
  ),
  ReportTypeOption(
    code: 'FOOD_SAFETY',
    labelKey: 'report_type_food_safety',
    icon: Icons.health_and_safety_outlined,
  ),
  ReportTypeOption(
    code: 'PRICE_SCAM',
    labelKey: 'report_type_price_scam',
    icon: Icons.price_change_outlined,
  ),
  ReportTypeOption(
    code: 'INAPPROPRIATE',
    labelKey: 'report_type_inappropriate',
    icon: Icons.report_gmailerrorred_outlined,
  ),
  ReportTypeOption(
    code: 'OTHER',
    labelKey: 'report_type_other',
    icon: Icons.more_horiz_rounded,
  ),
];

typedef SubmitReportCallback = Future<Map<String, dynamic>> Function({
  required String reportType,
  String? note,
});

/// Hiển thị hộp thoại cho phép người dùng báo cáo quán đóng cửa hoặc sai phạm.
Future<void> showReportRestaurantDialog({
  required BuildContext context,
  required Restaurant restaurant,
  required ApiService api,
  RoleLoginResponse? currentUser,
  SubmitReportCallback? onSubmit,
}) {
  return showEditorialDialog<void>(
    context: context,
    builder: (ctx) => ReportRestaurantDialog(
      restaurant: restaurant,
      api: api,
      currentUser: currentUser,
      onSubmit: onSubmit,
      parentContext: context,
    ),
  );
}

class ReportRestaurantDialog extends StatefulWidget {
  final Restaurant restaurant;
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final SubmitReportCallback? onSubmit;
  final BuildContext parentContext;

  const ReportRestaurantDialog({
    super.key,
    required this.restaurant,
    required this.api,
    required this.parentContext,
    this.currentUser,
    this.onSubmit,
  });

  @override
  State<ReportRestaurantDialog> createState() => _ReportRestaurantDialogState();
}

class _ReportRestaurantDialogState extends State<ReportRestaurantDialog> {
  final _shakeKey = GlobalKey<ShakeOnErrorState>();
  final TextEditingController _noteCtrl = TextEditingController();
  String _selectedType = 'CLOSED';
  String? _errorText;
  bool _submitting = false;

  @override
  void dispose() {
    _noteCtrl.dispose();
    super.dispose();
  }

  Future<void> _handleSubmit() async {
    if (_submitting) return;
    final trimmedNote = _noteCtrl.text.trim();
    if (_selectedType == 'OTHER' && trimmedNote.length < 5) {
      setState(() {
        _errorText = tr('report_other_note_required');
      });
      _shakeKey.currentState?.shake();
      return;
    }

    setState(() {
      _submitting = true;
      _errorText = null;
    });

    final messenger = ScaffoldMessenger.maybeOf(widget.parentContext);

    Map<String, dynamic> res;
    if (widget.onSubmit != null) {
      res = await widget.onSubmit!(
        reportType: _selectedType,
        note: trimmedNote.isNotEmpty ? trimmedNote : null,
      );
    } else {
      final u = widget.currentUser;
      res = await widget.api.reportRestaurantClosure(
        widget.restaurant.id,
        reportType: _selectedType,
        note: trimmedNote.isNotEmpty ? trimmedNote : null,
        userId: u?.id,
        userName: u?.fullName ?? u?.email,
      );
    }

    if (!mounted) return;
    Navigator.of(context).pop();

    if (messenger == null) return;

    final isSuccess = res['success'] == true;
    final msg = res['message']?.toString() ??
        (isSuccess ? tr('report_closed_success') : tr('report_failed_generic'));

    messenger
      ..clearSnackBars()
      ..showSnackBar(
        SnackBar(
          content: Row(
            children: [
              Icon(
                isSuccess ? Icons.check_circle_outline : Icons.info_outline,
                color: Colors.white,
                size: 20,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  msg,
                  style: GoogleFonts.nunito(fontWeight: FontWeight.w600),
                ),
              ),
            ],
          ),
          backgroundColor: isSuccess ? kBadgeGreen : kBadgeRed,
          duration: const Duration(seconds: 3),
          behavior: SnackBarBehavior.floating,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
        ),
      );
  }

  @override
  Widget build(BuildContext context) {
    final isOther = _selectedType == 'OTHER';

    return AlertDialog(
      backgroundColor: kSurfaceWhite,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(20),
        side: const BorderSide(color: kBorderColor),
      ),
      contentPadding: const EdgeInsets.fromLTRB(20, 16, 20, 12),
      title: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(
              color: kBadgeRed.withValues(alpha: 0.1),
              shape: BoxShape.circle,
            ),
            child: const Icon(Icons.flag_outlined, color: kBadgeRed, size: 20),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              tr('report_closed_title'),
              style: GoogleFonts.nunito(
                fontSize: 16.5,
                fontWeight: FontWeight.w800,
                color: kTextDark,
              ),
            ),
          ),
        ],
      ),
      content: SizedBox(
        width: double.maxFinite,
        child: SingleChildScrollView(
          child: ShakeOnError(
            key: _shakeKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
              Text(
                trArgs('report_closed_confirm_msg', {'name': widget.restaurant.name}),
                style: GoogleFonts.nunito(
                  fontSize: 13.5,
                  color: kTextMuted,
                  height: 1.4,
                ),
              ),
              const SizedBox(height: 10),
              ...kReportTypeOptions.map((opt) {
                final selected = _selectedType == opt.code;
                return Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: InkWell(
                    key: ValueKey('report_type_${opt.code}'),
                    borderRadius: BorderRadius.circular(10),
                    onTap: _submitting
                        ? null
                        : () {
                            setState(() {
                              _selectedType = opt.code;
                              if (opt.code != 'OTHER') {
                                _errorText = null;
                              }
                            });
                          },
                    child: AnimatedContainer(
                      duration: context.motion(const Duration(milliseconds: 180)),
                      curve: AppAnimationConfig.entranceCurve,
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                      decoration: BoxDecoration(
                        color: selected ? kSurfaceMuted : kSurfaceWhite,
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(
                          color: selected ? kPrimary : kBorderColor,
                          width: selected ? 1.4 : 1.0,
                        ),
                      ),
                      child: Row(
                        children: [
                          Icon(
                            opt.icon,
                            size: 18,
                            color: selected ? kPrimary : kTextMuted,
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              tr(opt.labelKey),
                              style: GoogleFonts.nunito(
                                fontSize: 13,
                                fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                                color: kTextDark,
                              ),
                            ),
                          ),
                          Icon(
                            selected
                                ? Icons.radio_button_checked_rounded
                                : Icons.radio_button_off_rounded,
                            size: 18,
                            color: selected ? kPrimary : kTextSecondary,
                          ),
                        ],
                      ),
                    ),
                  ),
                );
              }),
              const SizedBox(height: 6),
              TextField(
                key: const ValueKey('report_note_field'),
                controller: _noteCtrl,
                enabled: !_submitting,
                maxLines: 2,
                maxLength: 200,
                onChanged: (_) {
                  if (_errorText != null) {
                    setState(() => _errorText = null);
                  }
                },
                style: GoogleFonts.nunito(fontSize: 13, color: kTextDark),
                decoration: InputDecoration(
                  hintText: tr(isOther ? 'report_note_hint_required' : 'report_note_hint'),
                  hintStyle: GoogleFonts.nunito(fontSize: 12, color: kTextSecondary),
                  errorText: _errorText,
                  errorMaxLines: 2,
                  filled: true,
                  fillColor: kSurfaceMuted,
                  counterText: '',
                  contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(10),
                    borderSide: const BorderSide(color: kBorderColor),
                  ),
                  enabledBorder: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(10),
                    borderSide: const BorderSide(color: kBorderColor),
                  ),
                  focusedBorder: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(10),
                    borderSide: const BorderSide(color: kPrimary),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
      actionsPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
      actions: [
        TextButton(
          onPressed: _submitting ? null : () => Navigator.of(context).pop(),
          child: Text(
            tr('report_btn_cancel'),
            style: GoogleFonts.nunito(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: kTextMuted,
            ),
          ),
        ),
        PressableScale(
          enabled: !_submitting,
          child: FilledButton(
            key: const ValueKey('report_submit_btn'),
            style: FilledButton.styleFrom(
              backgroundColor: kBadgeRed,
              foregroundColor: Colors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            ),
            onPressed: _submitting ? null : _handleSubmit,
            child: _submitting
                ? const SizedBox(
                    width: 16,
                    height: 16,
                    child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                  )
                : Text(
                    tr('report_closed_submit'),
                    style: GoogleFonts.nunito(
                      fontSize: 13,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
          ),
        ),
      ],
    );
  }
}
