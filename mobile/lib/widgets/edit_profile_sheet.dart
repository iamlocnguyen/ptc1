import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../theme/app_colors.dart';
import 'app_animations.dart';

/// Bottom sheet chỉnh sửa thông tin cá nhân người dùng.
/// Trả về [UserProfile] mới qua [Navigator.pop] khi lưu thành công.
class EditProfileSheet extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse user;
  final UserProfile? initialProfile;

  const EditProfileSheet({
    super.key,
    required this.api,
    required this.user,
    this.initialProfile,
  });

  static Future<UserProfile?> show(
    BuildContext context, {
    required ApiService api,
    required RoleLoginResponse user,
    UserProfile? initialProfile,
  }) {
    return showEditorialSheet<UserProfile>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      backgroundColor: kScaffoldBg,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (_) => EditProfileSheet(
        api: api,
        user: user,
        initialProfile: initialProfile,
      ),
    );
  }

  @override
  State<EditProfileSheet> createState() => _EditProfileSheetState();
}

class _EditProfileSheetState extends State<EditProfileSheet> {
  final _formKey = GlobalKey<FormState>();
  final _shakeKey = GlobalKey<ShakeOnErrorState>();
  late final TextEditingController _nameCtrl;
  late final TextEditingController _phoneCtrl;
  late final TextEditingController _birthYearCtrl;
  late final TextEditingController _heightCtrl;
  late final TextEditingController _weightCtrl;

  String? _gender;
  bool _saving = false;
  bool _promptingDiscard = false;
  String? _submitError;
  late final String _initialSnapshot;

  static final RegExp _phoneRegex = RegExp(r'^[0-9+\-\s()]{8,20}$');

  String _currentSnapshot() =>
      '${_nameCtrl.text.trim()}|${_phoneCtrl.text.trim()}|${_birthYearCtrl.text.trim()}|${_heightCtrl.text.trim()}|${_weightCtrl.text.trim()}|${_gender ?? ''}';

  bool get _isDirty => _currentSnapshot() != _initialSnapshot;

  void _onFieldChanged() {
    if (mounted) setState(() {});
  }

  Future<void> _attemptClose() async {
    if (_saving || _promptingDiscard) return;
    if (!_isDirty) {
      if (mounted) Navigator.of(context).pop();
      return;
    }
    _promptingDiscard = true;
    final discard = await confirmDiscardChanges(context, dirty: true);
    _promptingDiscard = false;
    if (discard && mounted) Navigator.of(context).pop();
  }

  @override
  void initState() {
    super.initState();
    final p = widget.initialProfile;
    _nameCtrl = TextEditingController(
      text: (p?.fullName?.trim().isNotEmpty == true)
          ? p!.fullName!.trim()
          : (widget.user.fullName?.trim() ?? ''),
    );
    _phoneCtrl = TextEditingController(
      text: (p?.phone?.trim().isNotEmpty == true)
          ? p!.phone!.trim()
          : (widget.user.phone?.trim() ?? ''),
    );
    _birthYearCtrl = TextEditingController(
      text: p?.birthYear != null ? '${p!.birthYear}' : '',
    );
    _heightCtrl = TextEditingController(
      text: p?.heightCm != null ? _fmtNum(p!.heightCm!) : '',
    );
    _weightCtrl = TextEditingController(
      text: p?.weightKg != null ? _fmtNum(p!.weightKg!) : '',
    );
    const allowedGenders = {'male', 'female', 'other'};
    _gender = allowedGenders.contains(p?.gender) ? p!.gender : null;
    _initialSnapshot = _currentSnapshot();
    for (final ctrl in [_nameCtrl, _phoneCtrl, _birthYearCtrl, _heightCtrl, _weightCtrl]) {
      ctrl.addListener(_onFieldChanged);
    }
  }

  String _fmtNum(double v) => v == v.roundToDouble() ? '${v.toInt()}' : '$v';

  @override
  void dispose() {
    for (final ctrl in [_nameCtrl, _phoneCtrl, _birthYearCtrl, _heightCtrl, _weightCtrl]) {
      ctrl.removeListener(_onFieldChanged);
      ctrl.dispose();
    }
    super.dispose();
  }

  double? _parseNormalizedDouble(String raw) {
    final cleaned = raw.trim().replaceAll(',', '.');
    if (cleaned.isEmpty) return null;
    return double.tryParse(cleaned);
  }

  Future<void> _submit() async {
    if (_saving) return;
    setState(() => _submitError = null);
    if (!(_formKey.currentState?.validate() ?? false)) {
      _shakeKey.currentState?.shake();
      return;
    }

    final name = _nameCtrl.text.trim();
    final phone = _phoneCtrl.text.trim();
    final birthYearText = _birthYearCtrl.text.trim();
    final heightVal = _parseNormalizedDouble(_heightCtrl.text);
    final weightVal = _parseNormalizedDouble(_weightCtrl.text);

    final payload = <String, dynamic>{
      'full_name': name,
      'phone': phone.isEmpty ? null : phone,
      'gender': _gender,
      'birth_year': birthYearText.isEmpty ? null : int.parse(birthYearText),
      'height_cm': heightVal,
      'weight_kg': weightVal,
    };

    setState(() => _saving = true);
    try {
      final updated = await widget.api.updateUserProfile(widget.user.id, payload);
      if (!mounted) return;
      Navigator.of(context).pop(updated);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _saving = false;
        _submitError = tr('profile_update_err');
      });
    }
  }

  InputDecoration _inputDeco(String label, {String? hint, String? suffixText}) {
    return InputDecoration(
      labelText: label,
      hintText: hint,
      suffixText: suffixText,
      suffixStyle: GoogleFonts.nunito(
        color: kTextMuted,
        fontSize: 12.5,
        fontWeight: FontWeight.w700,
      ),
      labelStyle: const TextStyle(color: kTextSecondary, fontSize: 13),
      filled: true,
      fillColor: kScaffoldBg,
      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: kBorderColor),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: kBorderColor),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: kPrimary, width: 1.5),
      ),
    );
  }

  Widget _buildSectionCard({
    required String sectionTitle,
    required List<Widget> children,
  }) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: kSurfaceWhite,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: kBorderColor),
        boxShadow: kCardShadow,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            sectionTitle,
            style: GoogleFonts.nunito(
              fontSize: 11.5,
              fontWeight: FontWeight.w800,
              letterSpacing: 0.7,
              color: kTextSecondary,
            ),
          ),
          const SizedBox(height: 12),
          ...children,
        ],
      ),
    );
  }

  Widget _buildBmiPreview() {
    return ListenableBuilder(
      listenable: Listenable.merge([_heightCtrl, _weightCtrl]),
      builder: (context, _) {
        final h = _parseNormalizedDouble(_heightCtrl.text);
        final w = _parseNormalizedDouble(_weightCtrl.text);
        final isValid = h != null && w != null && h >= 50 && h <= 260 && w >= 10 && w <= 500;
        if (!isValid) {
          return Container(
            key: const ValueKey('edit_profile_bmi_preview'),
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
            decoration: BoxDecoration(
              color: kSurfaceMuted,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: kBorderColor),
            ),
            child: Row(
              children: [
                const Icon(Icons.monitor_weight_outlined, size: 16, color: kTextMuted),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    tr('bmi_preview_empty'),
                    style: GoogleFonts.nunito(fontSize: 12, fontWeight: FontWeight.w600, color: kTextMuted),
                  ),
                ),
              ],
            ),
          );
        }
        final hm = h / 100.0;
        final bmi = w / (hm * hm);
        final String label;
        final Color color;
        if (bmi < 18.5) {
          label = tr('bmi_skinny');
          color = kAmberGold;
        } else if (bmi < 23.0) {
          label = tr('bmi_normal_status');
          color = kBmiNormal;
        } else if (bmi < 25.0) {
          label = tr('bmi_overweight');
          color = kAmberGold;
        } else {
          label = tr('bmi_obese');
          color = kBadgeRed;
        }
        return Container(
          key: const ValueKey('edit_profile_bmi_preview'),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
          decoration: BoxDecoration(
            color: kSurfaceMuted,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: kBorderStrong),
          ),
          child: Row(
            children: [
              Container(width: 8, height: 8, decoration: BoxDecoration(color: color, shape: BoxShape.circle)),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'BMI ${bmi.toStringAsFixed(1)} · $label',
                  style: GoogleFonts.nunito(fontSize: 13, fontWeight: FontWeight.w800, color: color),
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final isVi = AppLanguage.instance.isVietnamese;
    final currentYear = DateTime.now().year;

    final genderField = DropdownButtonFormField<String?>(
      key: const ValueKey('edit_profile_gender_field'),
      initialValue: _gender,
      dropdownColor: kSurfaceWhite,
      decoration: _inputDeco(tr('profile_gender')),
      items: [
        DropdownMenuItem<String?>(
          value: null,
          child: Text(isVi ? 'Chưa chọn' : 'Unset'),
        ),
        DropdownMenuItem<String?>(
          value: 'male',
          child: Text(isVi ? 'Nam' : 'Male'),
        ),
        DropdownMenuItem<String?>(
          value: 'female',
          child: Text(isVi ? 'Nữ' : 'Female'),
        ),
        DropdownMenuItem<String?>(
          value: 'other',
          child: Text(isVi ? 'Khác' : 'Other'),
        ),
      ],
      onChanged: _saving ? null : (val) => setState(() => _gender = val),
    );

    final birthYearField = TextFormField(
      key: const ValueKey('edit_profile_birth_year_field'),
      controller: _birthYearCtrl,
      enabled: !_saving,
      scrollPadding: const EdgeInsets.only(bottom: 100),
      keyboardType: TextInputType.number,
      textInputAction: TextInputAction.next,
      decoration: _inputDeco(tr('profile_birth_year'), hint: '1998'),
      validator: (val) {
        final v = val?.trim() ?? '';
        if (v.isEmpty) return null;
        final yr = int.tryParse(v);
        if (yr == null || yr < 1920 || yr > currentYear) {
          return tr('profile_birth_year_err');
        }
        return null;
      },
    );

    return PopScope(
      canPop: !_saving && !_isDirty,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) _attemptClose();
      },
      child: Padding(
        padding: EdgeInsets.fromLTRB(
          16,
          10,
          16,
          MediaQuery.viewInsetsOf(context).bottom + 14,
        ),
        child: SafeArea(
          top: false,
          child: EditorialSheetEntrance(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Center(
                  child: Container(
                    width: 40,
                    height: 4,
                    decoration: BoxDecoration(
                      color: kBorderStrong,
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                const SizedBox(height: 10),
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            tr('edit_profile_title'),
                            style: GoogleFonts.nunito(
                              fontWeight: FontWeight.w800,
                              fontSize: 18.5,
                              color: kTextDark,
                            ),
                          ),
                          const SizedBox(height: 3),
                          Text(
                            tr('edit_profile_subtitle'),
                            style: GoogleFonts.nunito(
                              fontSize: 12.5,
                              fontWeight: FontWeight.w600,
                              color: kTextSecondary,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 8),
                    PressableScale(
                      scale: 0.92,
                      enabled: !_saving,
                      child: IconButton(
                        key: const ValueKey('edit_profile_close_btn'),
                        onPressed: _saving ? null : () => Navigator.of(context).maybePop(),
                        icon: const Icon(Icons.close_rounded, size: 22, color: kTextMuted),
                        constraints: const BoxConstraints(minWidth: 44, minHeight: 44),
                        padding: EdgeInsets.zero,
                        tooltip: tr('close'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),

                Flexible(
                  child: SingleChildScrollView(
                    keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
                    child: ShakeOnError(
                      key: _shakeKey,
                      child: Form(
                        key: _formKey,
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            _buildSectionCard(
                              sectionTitle: tr('profile_section_personal'),
                              children: [
                                TextFormField(
                                  initialValue: widget.user.email,
                                  readOnly: true,
                                  enabled: false,
                                  decoration: _inputDeco(tr('profile_email_readonly')),
                                ),
                                const SizedBox(height: 12),
                                TextFormField(
                                  key: const ValueKey('edit_profile_name_field'),
                                  controller: _nameCtrl,
                                  enabled: !_saving,
                                  scrollPadding: const EdgeInsets.only(bottom: 100),
                                  textInputAction: TextInputAction.next,
                                  decoration: _inputDeco(
                                    tr('profile_full_name'),
                                    hint: tr('profile_full_name_hint'),
                                  ),
                                  validator: (val) {
                                    final v = val?.trim() ?? '';
                                    if (v.isEmpty || v.length > 255) {
                                      return tr('profile_full_name_err');
                                    }
                                    return null;
                                  },
                                ),
                                const SizedBox(height: 12),
                                TextFormField(
                                  key: const ValueKey('edit_profile_phone_field'),
                                  controller: _phoneCtrl,
                                  enabled: !_saving,
                                  scrollPadding: const EdgeInsets.only(bottom: 100),
                                  keyboardType: TextInputType.phone,
                                  textInputAction: TextInputAction.next,
                                  decoration: _inputDeco(
                                    tr('profile_phone'),
                                    hint: tr('profile_phone_hint'),
                                  ),
                                  validator: (val) {
                                    final v = val?.trim() ?? '';
                                    if (v.isEmpty) return null;
                                    if (v.length > 50 || !_phoneRegex.hasMatch(v)) {
                                      return tr('profile_phone_err');
                                    }
                                    return null;
                                  },
                                ),
                                const SizedBox(height: 12),
                                LayoutBuilder(
                                  builder: (context, constraints) {
                                    if (constraints.maxWidth < 300) {
                                      return Column(
                                        children: [
                                          genderField,
                                          const SizedBox(height: 12),
                                          birthYearField,
                                        ],
                                      );
                                    }
                                    return Row(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Expanded(child: genderField),
                                        const SizedBox(width: 10),
                                        Expanded(child: birthYearField),
                                      ],
                                    );
                                  },
                                ),
                              ],
                            ),
                            const SizedBox(height: 12),

                            _buildSectionCard(
                              sectionTitle: tr('profile_section_body'),
                              children: [
                                Row(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Expanded(
                                      child: TextFormField(
                                        key: const ValueKey('edit_profile_height_field'),
                                        controller: _heightCtrl,
                                        enabled: !_saving,
                                        scrollPadding: const EdgeInsets.only(bottom: 100),
                                        keyboardType: const TextInputType.numberWithOptions(decimal: true),
                                        textInputAction: TextInputAction.next,
                                        decoration: _inputDeco(
                                          tr('profile_height_cm'),
                                          hint: '170',
                                          suffixText: 'cm',
                                        ),
                                        validator: (val) {
                                          final raw = val?.trim() ?? '';
                                          if (raw.isEmpty) return null;
                                          final h = _parseNormalizedDouble(raw);
                                          if (h == null || h < 50 || h > 260) {
                                            return tr('profile_height_err');
                                          }
                                          return null;
                                        },
                                      ),
                                    ),
                                    const SizedBox(width: 10),
                                    Expanded(
                                      child: TextFormField(
                                        key: const ValueKey('edit_profile_weight_field'),
                                        controller: _weightCtrl,
                                        enabled: !_saving,
                                        scrollPadding: const EdgeInsets.only(bottom: 100),
                                        keyboardType: const TextInputType.numberWithOptions(decimal: true),
                                        textInputAction: TextInputAction.done,
                                        decoration: _inputDeco(
                                          tr('profile_weight_kg'),
                                          hint: '65',
                                          suffixText: 'kg',
                                        ),
                                        validator: (val) {
                                          final raw = val?.trim() ?? '';
                                          if (raw.isEmpty) return null;
                                          final w = _parseNormalizedDouble(raw);
                                          if (w == null || w < 10 || w > 500) {
                                            return tr('profile_weight_err');
                                          }
                                          return null;
                                        },
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 12),
                                _buildBmiPreview(),
                              ],
                            ),

                            SmoothExpandCollapse(
                              expanded: _submitError != null,
                              child: Padding(
                                padding: const EdgeInsets.only(top: 12),
                                child: Text(
                                  _submitError ?? '',
                                  style: const TextStyle(
                                    color: kBadgeRed,
                                    fontSize: 13,
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(height: 4),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),

                const SizedBox(height: 12),
                PressableScale(
                  enabled: !_saving,
                  child: SizedBox(
                    width: double.infinity,
                    child: FilledButton(
                      key: const ValueKey('edit_profile_save_btn'),
                      onPressed: _saving ? null : _submit,
                      style: FilledButton.styleFrom(
                        backgroundColor: kPrimary,
                        foregroundColor: kSurfaceWhite,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(14),
                        ),
                        padding: const EdgeInsets.symmetric(vertical: 14),
                      ),
                      child: _saving
                          ? const SizedBox(
                              width: 20,
                              height: 20,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: kSurfaceWhite,
                              ),
                            )
                          : Text(
                              tr('profile_save_btn'),
                              style: GoogleFonts.nunito(
                                fontWeight: FontWeight.w800,
                                fontSize: 15,
                              ),
                            ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
