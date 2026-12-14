import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../theme/app_colors.dart';
import 'app_animations.dart';

class ReportTypeOption {
  final String code;
  final String label;
  final IconData icon;

  const ReportTypeOption({
    required this.code,
    required this.label,
    required this.icon,
  });
}

const List<ReportTypeOption> kReportTypeOptions = [
  ReportTypeOption(
    code: 'CLOSED',
    label: 'Quán đã đóng cửa / Ngừng hoạt động',
    icon: Icons.storefront_outlined,
  ),
  ReportTypeOption(
    code: 'WRONG_INFO',
    label: 'Sai thông tin (địa chỉ, giờ mở, giá, SĐT)',
    icon: Icons.edit_location_alt_outlined,
  ),
  ReportTypeOption(
    code: 'FOOD_SAFETY',
    label: 'Mất vệ sinh / An toàn thực phẩm',
    icon: Icons.health_and_safety_outlined,
  ),
  ReportTypeOption(
    code: 'PRICE_SCAM',
    label: 'Chặt chém / Thu phí sai niêm yết',
    icon: Icons.price_change_outlined,
  ),
  ReportTypeOption(
    code: 'INAPPROPRIATE',
    label: 'Nội dung, ảnh không phù hợp / Quán ảo',
    icon: Icons.report_gmailerrorred_outlined,
  ),
  ReportTypeOption(
    code: 'OTHER',
    label: 'Sai phạm khác',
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
        _errorText = 'Vui lòng nhập mô tả tối thiểu 5 ký tự cho mục "Sai phạm khác".';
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
        (isSuccess ? 'Đã ghi nhận báo cáo. Cảm ơn bạn!' : 'Không thể gửi báo cáo');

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
                  style: appFont(fontWeight: FontWeight.w600),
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
              'Báo cáo quán ăn',
              style: appFont(
                fontSize: 16,
                fontWeight: FontWeight.w700,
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
                'Chọn vấn đề bạn gặp phải với quán "${widget.restaurant.name}":',
                style: appFont(
                  fontSize: 14,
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
                              opt.label,
                              style: appFont(
                                fontSize: 13,
                                fontWeight: selected ? FontWeight.w700 : FontWeight.w600,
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
                style: appFont(fontSize: 13, color: kTextDark),
                decoration: InputDecoration(
                  hintText: isOther
                      ? 'Mô tả chi tiết sai phạm (bắt buộc, tối thiểu 5 ký tự)...'
                      : 'Ghi chú thêm (ví dụ: dỡ biển, sai giờ mở cửa... tuỳ chọn)',
                  hintStyle: appFont(fontSize: 12, color: kTextSecondary),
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
            'Hủy',
            style: appFont(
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
                    'Gửi báo cáo',
                    style: appFont(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
          ),
        ),
      ],
    );
  }
}
