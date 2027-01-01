import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../theme/app_typography.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../utils/helpers.dart';
import '../theme/app_colors.dart';
import 'app_animations.dart';

// ==========================================
// FORM ĐĂNG NHẬP / ĐĂNG KÝ CHUẨN MOCKUP NUTRIFOOD PTC1
// ==========================================
class AuthFormModal extends StatefulWidget {
  final ApiService api;
  final bool initialRegister;
  final bool showSkip;
  final Function(RoleLoginResponse) onSuccess;
  final void Function(RoleLoginResponse user, bool isNewRegistration)? onAuthSuccess;

  const AuthFormModal({
    super.key,
    required this.api,
    this.initialRegister = false,
    this.showSkip = false,
    required this.onSuccess,
    this.onAuthSuccess,
  });

  @override
  State<AuthFormModal> createState() => _AuthFormModalState();
}

class _AuthFormModalState extends State<AuthFormModal> {
  final _shakeKey = GlobalKey<ShakeOnErrorState>();
  // ============================================================================
  // NHÓM 1: CONTROLLERS & BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  late bool _isRegister;
  final _emailCtrl = TextEditingController();
  final _passwordCtrl = TextEditingController();
  final _nameCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController();
  final _confirmPasswordCtrl = TextEditingController();

  final _nameFocusNode = FocusNode();
  final _emailFocusNode = FocusNode();
  final _phoneFocusNode = FocusNode();

  bool _loading = false;
  String? _generalError;
  String? _nameError;
  String? _emailError;
  String? _phoneError;
  String? _passwordError;
  String? _confirmPasswordError;

  bool _obscurePassword = true;
  bool _obscureConfirmPassword = true;
  bool _rememberLogin = true;
  /// Unchecked by default per UC-01 & Law 91/2025/QH15.
  bool _agreeTerms = false;

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    _isRegister = widget.initialRegister;

    _nameFocusNode.addListener(() {
      if (!_nameFocusNode.hasFocus) {
        final name = _nameCtrl.text.trim();
        if (_isRegister && name.length > 255) {
          if (mounted) setState(() => _nameError = 'Họ tên quá dài.');
        }
      }
    });

    _emailFocusNode.addListener(() {
      if (!_emailFocusNode.hasFocus) {
        final email = _emailCtrl.text.trim();
        if (email.isNotEmpty && !_isEmailValid(email)) {
          if (mounted) setState(() => _emailError = 'Email không hợp lệ hoặc đã được sử dụng.');
        }
      }
    });

    _phoneFocusNode.addListener(() {
      if (!_phoneFocusNode.hasFocus) {
        final phone = _phoneCtrl.text.trim();
        // Phone is optional per FR-U01 & Table 3.56; when entered must match ^0[0-9]{9}$
        if (phone.isNotEmpty && !RegExp(r'^0[0-9]{9}$').hasMatch(phone)) {
          if (mounted) setState(() => _phoneError = 'Số điện thoại không hợp lệ.');
        }
      }
    });
  }

  @override
  void dispose() {
    _nameFocusNode.dispose();
    _emailFocusNode.dispose();
    _phoneFocusNode.dispose();
    _emailCtrl.dispose();
    _passwordCtrl.dispose();
    _nameCtrl.dispose();
    _phoneCtrl.dispose();
    _confirmPasswordCtrl.dispose();
    super.dispose();
  }

  // ============================================================================
  // NHÓM 3: XÁC THỰC DỮ LIỆU & GỬI FORM (VALIDATION & SUBMIT)
  // ============================================================================
  bool _isEmailValid(String email) {
    return RegExp(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$').hasMatch(email);
  }

  Future<void> _submit() async {
    final email = _emailCtrl.text.trim();
    final pwd = _passwordCtrl.text;

    String? nameErr;
    String? emailErr;
    if (email.isEmpty) {
      emailErr = 'Vui lòng nhập Email';
    } else if (!_isEmailValid(email)) {
      emailErr = 'Địa chỉ email không đúng định dạng\nVí dụ: ptc1@gmail.com';
    }

    String? pwdErr;
    if (pwd.isEmpty) {
      pwdErr = 'Vui lòng nhập mật khẩu';
    } else if (_isRegister &&
        (pwd.length < 8 ||
            pwd.length > 64 ||
            !RegExp(r'[A-Za-z]').hasMatch(pwd) ||
            !RegExp(r'[0-9]').hasMatch(pwd))) {
      pwdErr = 'Mật khẩu chưa đủ yêu cầu. Cần 8–64 ký tự gồm cả chữ và số.';
    }

    String? confirmPwdErr;
    String? phoneErr;
    String? consentErr;
    if (_isRegister) {
      final name = _nameCtrl.text.trim();
      if (name.length > 255) {
        nameErr = 'Họ tên quá dài.';
      }

      final phone = _phoneCtrl.text.trim();
      if (phone.isNotEmpty && !RegExp(r'^0[0-9]{9}$').hasMatch(phone)) {
        phoneErr = 'Số điện thoại không hợp lệ.';
      }

      final confirmPwd = _confirmPasswordCtrl.text;
      if (confirmPwd.isEmpty) {
        confirmPwdErr = 'Vui lòng xác nhận lại mật khẩu';
      } else if (confirmPwd != pwd) {
        confirmPwdErr = 'Mật khẩu xác nhận không trùng khớp';
      }

      if (!_agreeTerms) {
        consentErr = 'Bạn cần đồng ý để tạo tài khoản.';
      }
    }

    if (nameErr != null ||
        emailErr != null ||
        pwdErr != null ||
        confirmPwdErr != null ||
        phoneErr != null ||
        consentErr != null) {
      setState(() {
        _nameError = nameErr;
        _emailError = emailErr;
        _passwordError = pwdErr;
        _confirmPasswordError = confirmPwdErr;
        _phoneError = phoneErr;
        _generalError = consentErr;
      });
      _shakeKey.currentState?.shake();
      return;
    }

    setState(() {
      _nameError = null;
      _emailError = null;
      _passwordError = null;
      _confirmPasswordError = null;
      _phoneError = null;
      _generalError = null;
      _loading = true;
    });

    final navigator = Navigator.of(context);
    final isReg = _isRegister;

    try {
      RoleLoginResponse res;
      if (!isReg) {
        res = await widget.api.loginUser(email, pwd);
      } else {
        final confirmPwd = _confirmPasswordCtrl.text;
        final name = _nameCtrl.text.trim();
        final phone = _phoneCtrl.text.trim();
        res = await widget.api.registerUser(email, pwd, name, phone, confirmPwd, _agreeTerms);
      }
      if (mounted) {
        navigator.pop();
        widget.onAuthSuccess?.call(res, isReg);
        widget.onSuccess(res);
      }
    } catch (e) {
      if (mounted) {
        final errStr = e.toString().toLowerCase();
        if (errStr.contains('401') ||
            errStr.contains('incorrect') ||
            errStr.contains('sai email') ||
            errStr.contains('tài khoản hoặc mật khẩu không chính xác') ||
            errStr.contains('unauthorized')) {
          setState(() {
            _generalError = 'Tài khoản hoặc mật khẩu không chính xác. Vui lòng kiểm tra lại!';
          });
        } else {
          setState(() {
            _generalError = formatErrorMessage(e);
          });
        }
        _shakeKey.currentState?.shake();
      }
    } finally {
      if (mounted) {
        setState(() {
          _loading = false;
        });
      }
    }
  }

  void _showLegalDocument({required String title, required String content}) {
    showEditorialDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: const BorderSide(color: kBorderColor),
        ),
        backgroundColor: kSurfaceWhite,
        title: Text(title, style: appFont(fontSize: 16, fontWeight: FontWeight.w700, color: kTextDark)),
        content: SingleChildScrollView(
          child: Text(content, style: appFont(fontSize: 13, color: kTextBody, height: 1.5)),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: Text('Đóng', style: appFont(fontWeight: FontWeight.w600, color: kPrimary)),
          ),
        ],
      ),
    );
  }

  // ============================================================================
  // NHÓM 4: TIỆN ÍCH TƯƠNG TÁC (FORGOT PASSWORD)
  // ============================================================================
  void _showForgotPassword() {
    const supportEmail = 'hotro@ptc1.vn';
    final messenger = ScaffoldMessenger.maybeOf(context);
    showEditorialDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: const BorderSide(color: kBorderColor),
        ),
        backgroundColor: kSurfaceWhite,
        title: Row(
          children: [
            Container(
              width: 36,
              height: 36,
              decoration: BoxDecoration(
                color: kPrimarySoft,
                borderRadius: BorderRadius.circular(10),
              ),
              child: const Icon(Icons.lock_reset_rounded, color: kPrimary, size: 20),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                'Quên mật khẩu',
                style: appFont(
                  fontWeight: FontWeight.w700,
                  fontSize: 16,
                  color: kTextDark,
                ),
              ),
            ),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              'Vui lòng liên hệ ban quản trị hệ thống \${AppConstants.brandName} hoặc gửi email hỗ trợ đến hotro@ptc1.vn để được hỗ trợ cấp lại mật khẩu an toàn.',
              style: appFont(
                fontSize: 14,
                height: 1.45,
                color: kTextSecondary,
              ),
            ),
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              decoration: BoxDecoration(
                color: kSurfaceMuted,
                borderRadius: BorderRadius.circular(12),
                border: const Border.fromBorderSide(BorderSide(color: kBorderColor)),
              ),
              child: Row(
                children: [
                  const Icon(Icons.mail_outline_rounded, size: 18, color: kPrimary),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      supportEmail,
                      style: appFont(
                        fontSize: 14,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                      ),
                    ),
                  ),
                  IconButton(
                    key: const ValueKey('forgot_pwd_copy_email_btn'),
                    icon: const Icon(Icons.copy_rounded, size: 18, color: kPrimary),
                    tooltip: 'Sao chép email',
                    constraints: const BoxConstraints(minWidth: 40, minHeight: 40),
                    padding: EdgeInsets.zero,
                    onPressed: () async {
                      await Clipboard.setData(const ClipboardData(text: supportEmail));
                      if (ctx.mounted) {
                        messenger?.showSnackBar(
                          const SnackBar(
                            content: Text('Đã sao chép email hỗ trợ'),
                            backgroundColor: kPrimary,
                            behavior: SnackBarBehavior.floating,
                          ),
                        );
                      }
                    },
                  ),
                ],
              ),
            ),
          ],
        ),
        actions: [
          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: kPrimary,
              foregroundColor: kBtnPrimaryFg,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
            ),
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Đóng'),
          ),
        ],
      ),
    );
  }

  // ============================================================================
  // NHÓM 5: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: const BoxDecoration(
        color: kScaffoldBg,
        borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
      ),
      child: SingleChildScrollView(
        child: EditorialSheetEntrance(
          child: Padding(
            padding: EdgeInsets.only(
              left: 20,
              right: 20,
              top: 12,
              bottom: MediaQuery.of(context).viewInsets.bottom + 24,
            ),
            child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Thanh kéo drag handle gọn gàng
              Center(
                child: Container(
                  width: 44,
                  height: 4.5,
                  decoration: BoxDecoration(
                    color: kBorderStrong,
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
              ),
              const SizedBox(height: 8),

              // Header tiêu đề kèm nút đóng X góc trên phải (vùng bấm >= 44px)
              Stack(
                alignment: Alignment.center,
                children: [
                  Center(
                    child: Text(
                      !_isRegister ? 'Đăng nhập tài khoản' : 'Tạo tài khoản',
                      style: appFont(
                        fontSize: 18,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                      ),
                    ),
                  ),
                  Positioned(
                    right: 0,
                    child: SizedBox(
                      width: 44,
                      height: 44,
                      child: IconButton(
                        icon: const Icon(Icons.close_rounded, size: 24, color: kTextMuted),
                        padding: EdgeInsets.zero,
                        constraints: const BoxConstraints(minWidth: 44, minHeight: 44),
                        onPressed: () => Navigator.of(context).pop(),
                        tooltip: 'Đóng',
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),

              // 4. Tab Switcher bo tròn: [Đăng nhập] | [Đăng ký]
              Container(
                height: 44,
                padding: const EdgeInsets.all(4),
                decoration: BoxDecoration(
                  color: kSurfaceMuted,
                  borderRadius: BorderRadius.circular(22),
                  border: Border.all(color: kBorderColor),
                ),
                child: Row(
                  children: [
                    Expanded(
                      child: InkWell(
                        onTap: () {
                          if (_isRegister) {
                            setState(() {
                              _isRegister = false;
                              _generalError = null;
                              _nameError = null;
                              _emailError = null;
                              _phoneError = null;
                              _passwordError = null;
                              _confirmPasswordError = null;
                            });
                          }
                        },
                        borderRadius: BorderRadius.circular(18),
                        child: AnimatedContainer(
                          duration: AppAnimationConfig.scaled(context, const Duration(milliseconds: 220)),
                          curve: AppAnimationConfig.entranceCurve,
                          decoration: BoxDecoration(
                            color: !_isRegister ? Colors.white : Colors.transparent,
                            borderRadius: BorderRadius.circular(18),
                            boxShadow: !_isRegister
                                ? [
                                    BoxShadow(
                                      color: const Color(0xFF0F172A).withValues(alpha: 0.06),
                                      blurRadius: 8,
                                      offset: const Offset(0, 2),
                                    ),
                                  ]
                                : null,
                          ),
                          alignment: Alignment.center,
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              if (!_isRegister) ...[
                                const Icon(Icons.login_rounded, size: 16, color: kAuthCtaTeal),
                                const SizedBox(width: 6),
                              ],
                              Flexible(
                                child: Text(
                                  'Đăng nhập',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: appFont(
                                    fontSize: 14,
                                    fontWeight: FontWeight.w700,
                                    color: !_isRegister ? kAuthCtaTeal : const Color(0xFF64748B),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                    Expanded(
                      child: InkWell(
                        onTap: () {
                          if (!_isRegister) {
                            setState(() {
                              _isRegister = true;
                              _generalError = null;
                              _nameError = null;
                              _emailError = null;
                              _phoneError = null;
                              _passwordError = null;
                              _confirmPasswordError = null;
                            });
                          }
                        },
                        borderRadius: BorderRadius.circular(18),
                        child: AnimatedContainer(
                          duration: AppAnimationConfig.scaled(context, const Duration(milliseconds: 220)),
                          curve: AppAnimationConfig.entranceCurve,
                          decoration: BoxDecoration(
                            color: _isRegister ? Colors.white : Colors.transparent,
                            borderRadius: BorderRadius.circular(18),
                            boxShadow: _isRegister
                                ? [
                                    BoxShadow(
                                      color: const Color(0xFF0F172A).withValues(alpha: 0.06),
                                      blurRadius: 8,
                                      offset: const Offset(0, 2),
                                    ),
                                  ]
                                : null,
                          ),
                          alignment: Alignment.center,
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              if (_isRegister) ...[
                                const Icon(Icons.person_add_alt_1_rounded, size: 16, color: kAuthCtaTeal),
                                const SizedBox(width: 6),
                              ],
                              Flexible(
                                child: Text(
                                  'Đăng ký',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: appFont(
                                    fontSize: 14,
                                    fontWeight: FontWeight.w700,
                                    color: _isRegister ? kAuthCtaTeal : const Color(0xFF64748B),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),

              // Thông báo lỗi nếu có
              SmoothExpandCollapse(
                expanded: _generalError != null,
                child: Padding(
                  padding: const EdgeInsets.only(top: 12),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                    decoration: BoxDecoration(
                      color: Colors.red.shade50,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: Colors.red.shade200),
                    ),
                    child: Text(
                      '⚠️ ${_generalError ?? ''}',
                      style: appFont(color: Colors.red.shade800, fontSize: 13, fontWeight: FontWeight.w600),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 14),

              // 5. White Form Card chứa các trường nhập liệu
              ShakeOnError(
                key: _shakeKey,
                child: Container(
                  padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: kSurfaceWhite,
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: kBorderColor),
                  boxShadow: kCardShadow,
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    // A. Trường: Họ và tên (chỉ khi đăng ký)
                    if (_isRegister) ...[
                      Row(
                        children: [
                          const Icon(Icons.assignment_ind_outlined, size: 15, color: kPrimary),
                          const SizedBox(width: 6),
                          Text(
                            'Họ và tên',
                            style: appFont(fontSize: 13, fontWeight: FontWeight.w700, color: kTextSecondary),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      _AuthInputField(
                        controller: _nameCtrl,
                        focusNode: _nameFocusNode,
                        hintText: 'Nhập họ và tên',
                        prefixIcon: Icons.person_outline_rounded,
                        hasError: _nameError != null,
                        onChanged: (val) {
                          if (_nameError != null) setState(() => _nameError = null);
                          setState(() {});
                        },
                      ),
                      if (_nameError != null) ...[
                        const SizedBox(height: 4),
                        Text(_nameError!, style: appFont(color: Colors.red, fontSize: 12)),
                      ],
                      const SizedBox(height: 12),
                    ],

                    // B. Trường: Email
                    Row(
                      children: [
                        const Text('@', style: TextStyle(color: kPrimary, fontWeight: FontWeight.bold, fontSize: 14)),
                        const SizedBox(width: 6),
                        Text(
                          'Email',
                          style: appFont(fontSize: 13, fontWeight: FontWeight.w700, color: const Color(0xFF334155)),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    _AuthInputField(
                      controller: _emailCtrl,
                      focusNode: _emailFocusNode,
                      hintText: 'Nhập email của bạn',
                      prefixIcon: Icons.mail_outline_rounded,
                      keyboardType: TextInputType.emailAddress,
                      hasError: _emailError != null,
                      onChanged: (val) {
                        final trimmed = val.trim();
                        if (_isEmailValid(trimmed) || (trimmed.isNotEmpty && _emailError == 'Vui lòng nhập Email')) {
                          if (_emailError != null) setState(() => _emailError = null);
                        }
                        setState(() {});
                      },
                      suffix: _isEmailValid(_emailCtrl.text.trim())
                          ? const Icon(Icons.check_circle_rounded, size: 18, color: kPrimary)
                          : null,
                    ),
                    if (_emailError != null) ...[
                      const SizedBox(height: 4),
                      Text(_emailError!, style: appFont(color: Colors.red, fontSize: 12)),
                    ],
                    const SizedBox(height: 12),

                    // C. Trường: Số điện thoại (chỉ khi đăng ký)
                    if (_isRegister) ...[
                      Row(
                        children: [
                          const Icon(Icons.phone_outlined, size: 15, color: kPrimary),
                          const SizedBox(width: 6),
                          Text(
                            'Số điện thoại',
                            style: appFont(fontSize: 13, fontWeight: FontWeight.w700, color: const Color(0xFF334155)),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      _AuthInputField(
                        controller: _phoneCtrl,
                        focusNode: _phoneFocusNode,
                        hintText: 'Nhập số điện thoại',
                        prefixIcon: Icons.phone_android_rounded,
                        keyboardType: TextInputType.phone,
                        hasError: _phoneError != null,
                        onChanged: (val) {
                          if (_phoneError != null) setState(() => _phoneError = null);
                          setState(() {});
                        },
                      ),
                      if (_phoneError != null) ...[
                        const SizedBox(height: 4),
                        Text(_phoneError!, style: appFont(color: Colors.red, fontSize: 12)),
                      ],
                      const SizedBox(height: 12),
                    ],

                    // D. Trường: Mật khẩu
                    Row(
                      children: [
                        const Icon(Icons.vpn_key_outlined, size: 15, color: kPrimary),
                        const SizedBox(width: 6),
                        Text(
                          'Mật khẩu',
                          style: appFont(fontSize: 13, fontWeight: FontWeight.w700, color: kTextSecondary),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    _AuthInputField(
                      controller: _passwordCtrl,
                      hintText: _isRegister ? 'Ít nhất 6 ký tự' : 'Nhập mật khẩu',
                      prefixIcon: Icons.lock_outline_rounded,
                      obscureText: _obscurePassword,
                      hasError: _passwordError != null,
                      onChanged: (val) {
                        if (_passwordError != null) setState(() => _passwordError = null);
                        setState(() {});
                      },
                      suffix: IconButton(
                        icon: Icon(
                          _obscurePassword ? Icons.visibility_outlined : Icons.visibility_off_outlined,
                          size: 19,
                          color: kTextMuted,
                        ),
                        padding: EdgeInsets.zero,
                        constraints: const BoxConstraints(),
                        onPressed: () => setState(() => _obscurePassword = !_obscurePassword),
                      ),
                    ),
                    if (_passwordError != null) ...[
                      const SizedBox(height: 4),
                      Text(_passwordError!, style: appFont(color: Colors.red, fontSize: 12)),
                    ],

                    // Thanh đo độ mạnh mật khẩu (chỉ khi đăng ký)
                    if (_isRegister) ...[
                      const SizedBox(height: 8),
                      Row(
                        children: List.generate(5, (i) {
                          final pwd = _passwordCtrl.text;
                          final hasMinLength = pwd.length > 6;
                          final hasLowercase = RegExp(r'[a-z]').hasMatch(pwd);
                          final hasUppercase = RegExp(r'[A-Z]').hasMatch(pwd);
                          final hasDigit = RegExp(r'[0-9]').hasMatch(pwd);
                          final hasSpecialChar = RegExp(r'[!@#%^&*(),.?":{}|<>\-_=+[\]\\;/`~]').hasMatch(pwd) || pwd.contains(String.fromCharCode(36));

                          int score = 0;
                          if (hasMinLength) score++;
                          if (hasLowercase) score++;
                          if (hasUppercase) score++;
                          if (hasDigit) score++;
                          if (hasSpecialChar) score++;

                          final active = score > i;
                          Color barColor = const Color(0xFFCBD5E1);
                          if (active) {
                            if (score >= 5) {
                              barColor = const Color(0xFF15803D);
                            } else if (score == 4) {
                              barColor = const Color(0xFF16A34A);
                            } else if (score == 3) {
                              barColor = const Color(0xFFF59E0B);
                            } else {
                              barColor = const Color(0xFFEF4444);
                            }
                          }
                          return Expanded(
                            child: AnimatedContainer(
                              duration: context.motion(const Duration(milliseconds: 220)),
                              curve: AppAnimationConfig.entranceCurve,
                              height: 4,
                              margin: EdgeInsets.only(right: i < 4 ? 4 : 0),
                              decoration: BoxDecoration(
                                color: barColor,
                                borderRadius: BorderRadius.circular(2),
                              ),
                            ),
                          );
                        }),
                      ),
                      const SizedBox(height: 6),
                      Builder(
                        builder: (context) {
                          final pwd = _passwordCtrl.text;
                          final hasMinLength = pwd.length > 6;
                          final hasLowercase = RegExp(r'[a-z]').hasMatch(pwd);
                          final hasUppercase = RegExp(r'[A-Z]').hasMatch(pwd);
                          final hasDigit = RegExp(r'[0-9]').hasMatch(pwd);
                          final hasSpecialChar = RegExp(r'[!@#%^&*(),.?":{}|<>\-_=+[\]\\;/`~]').hasMatch(pwd) || pwd.contains(String.fromCharCode(36));

                          int score = 0;
                          if (hasMinLength) score++;
                          if (hasLowercase) score++;
                          if (hasUppercase) score++;
                          if (hasDigit) score++;
                          if (hasSpecialChar) score++;

                          Color strengthColor;
                          String strengthText;
                          IconData strengthIcon;

                          if (pwd.isEmpty) {
                            strengthColor = const Color(0xFF64748B);
                            strengthText = 'Mật khẩu yếu';
                            strengthIcon = Icons.shield_outlined;
                          } else if (score >= 5) {
                            strengthColor = const Color(0xFF15803D);
                            strengthText = 'Mật khẩu rất mạnh';
                            strengthIcon = Icons.shield_rounded;
                          } else if (score == 4) {
                            strengthColor = const Color(0xFF16A34A);
                            strengthText = 'Mật khẩu tốt';
                            strengthIcon = Icons.shield_rounded;
                          } else if (score == 3) {
                            strengthColor = const Color(0xFFD97706);
                            strengthText = 'Mật khẩu trung bình';
                            strengthIcon = Icons.shield_outlined;
                          } else {
                            strengthColor = const Color(0xFFDC2626);
                            strengthText = 'Mật khẩu yếu';
                            strengthIcon = Icons.shield_outlined;
                          }

                          return Wrap(
                            crossAxisAlignment: WrapCrossAlignment.center,
                            spacing: 4,
                            runSpacing: 2,
                            children: [
                              Text('Độ mạnh mật khẩu: ', style: appFont(fontSize: 12, color: const Color(0xFF64748B))),
                              Icon(strengthIcon, size: 12.5, color: strengthColor),
                              Text(
                                strengthText,
                                style: appFont(fontSize: 12, color: strengthColor, fontWeight: FontWeight.w700),
                              ),
                            ],
                          );
                        },
                      ),
                      const SizedBox(height: 12),

                      // E. Trường: Xác nhận mật khẩu
                      Row(
                        children: [
                          const Icon(Icons.history_rounded, size: 15, color: kPrimary),
                          const SizedBox(width: 6),
                          Text(
                            'Xác nhận mật khẩu',
                            style: appFont(fontSize: 13, fontWeight: FontWeight.w700, color: const Color(0xFF334155)),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      _AuthInputField(
                        controller: _confirmPasswordCtrl,
                        hintText: 'Nhập lại mật khẩu',
                        prefixIcon: Icons.shield_outlined,
                        obscureText: _obscureConfirmPassword,
                        hasError: _confirmPasswordError != null,
                        onChanged: (val) {
                          if (_confirmPasswordError != null) setState(() => _confirmPasswordError = null);
                          setState(() {});
                        },
                        suffix: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            if (_confirmPasswordCtrl.text.isNotEmpty && _confirmPasswordCtrl.text == _passwordCtrl.text) ...[
                              const Icon(Icons.check_circle_rounded, size: 18, color: kPrimary),
                              const SizedBox(width: 6),
                            ],
                            IconButton(
                              icon: Icon(
                                _obscureConfirmPassword ? Icons.visibility_outlined : Icons.visibility_off_outlined,
                                size: 19,
                                color: const Color(0xFF64748B),
                              ),
                              padding: EdgeInsets.zero,
                              constraints: const BoxConstraints(),
                              onPressed: () => setState(() => _obscureConfirmPassword = !_obscureConfirmPassword),
                            ),
                          ],
                        ),
                      ),
                      if (_confirmPasswordError != null) ...[
                        const SizedBox(height: 4),
                        Text(_confirmPasswordError!, style: appFont(color: Colors.red, fontSize: 12)),
                      ],
                    ],
                    const SizedBox(height: 12),

                    // F. Tùy chọn Ghi nhớ & Quên mật khẩu / Điều khoản
                    if (!_isRegister)
                      Row(
                        children: [
                          Expanded(
                            child: InkWell(
                              onTap: () => setState(() => _rememberLogin = !_rememberLogin),
                              borderRadius: BorderRadius.circular(8),
                              child: Padding(
                                padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 2),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Container(
                                      width: 18,
                                      height: 18,
                                      decoration: BoxDecoration(
                                        color: _rememberLogin ? kPrimary : kSurfaceWhite,
                                        borderRadius: BorderRadius.circular(5),
                                        border: Border.all(color: _rememberLogin ? kPrimary : kBorderStrong),
                                      ),
                                      child: _rememberLogin
                                          ? const Icon(Icons.check, size: 13, color: kBtnPrimaryFg)
                                          : null,
                                    ),
                                    const SizedBox(width: 6),
                                    Flexible(
                                      child: Text(
                                        'Ghi nhớ đăng nhập',
                                        maxLines: 2,
                                        style: appFont(
                                          fontSize: 13,
                                          fontWeight: FontWeight.w600,
                                          color: kTextSecondary,
                                        ),
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ),
                          const SizedBox(width: 4),
                          ConstrainedBox(
                            constraints: const BoxConstraints(maxWidth: 165),
                            child: TextButton(
                              key: const ValueKey('auth_forgot_password_btn'),
                              onPressed: _showForgotPassword,
                              style: TextButton.styleFrom(
                                minimumSize: const Size(44, 44),
                                tapTargetSize: MaterialTapTargetSize.padded,
                                padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 6),
                                foregroundColor: kPrimary,
                                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                                textStyle: appFont(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w700,
                                  decoration: TextDecoration.underline,
                                  decorationColor: kBorderStrong,
                                ),
                              ),
                              child: const FittedBox(
                                fit: BoxFit.scaleDown,
                                child: Text(
                                  'Quên mật khẩu?',
                                  maxLines: 1,
                                ),
                              ),
                            ),
                          ),
                        ],
                      )
                    else
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          InkWell(
                            onTap: () => setState(() => _agreeTerms = !_agreeTerms),
                            borderRadius: BorderRadius.circular(6),
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Container(
                                  width: 18,
                                  height: 18,
                                  margin: const EdgeInsets.only(top: 2),
                                  decoration: BoxDecoration(
                                    color: _agreeTerms ? kPrimary : kSurfaceWhite,
                                    borderRadius: BorderRadius.circular(5),
                                    border: Border.all(color: _agreeTerms ? kPrimary : kBorderStrong),
                                  ),
                                  child: _agreeTerms
                                      ? const Icon(Icons.check, size: 13, color: kBtnPrimaryFg)
                                      : null,
                                ),
                                const SizedBox(width: 8),
                                Expanded(
                                  child: Text(
                                    'Tôi đồng ý với Điều khoản sử dụng và Chính sách bảo vệ dữ liệu cá nhân.',
                                    style: appFont(fontSize: 12, color: kTextSecondary, height: 1.3, fontWeight: FontWeight.w500),
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(height: 6),
                          Padding(
                            padding: const EdgeInsets.only(left: 26),
                            child: Wrap(
                              spacing: 12,
                              children: [
                                GestureDetector(
                                  onTap: () => _showLegalDocument(
                                    title: 'Điều khoản sử dụng',
                                    content:
                                        'Hệ thống gợi ý địa điểm quán ăn theo ngữ cảnh phục vụ nhu cầu tra cứu, định vị và đánh giá quán ăn tại chỗ. Thông tin năng lượng calo và nhãn dị ứng chỉ mang tính tham khảo; người dùng có tiền sử dị ứng cần xác nhận trực tiếp với quán ăn trước khi sử dụng.',
                                  ),
                                  child: Text(
                                    'Xem Điều khoản sử dụng',
                                    style: appFont(fontSize: 11.5, color: kPrimary, fontWeight: FontWeight.w600, decoration: TextDecoration.underline),
                                  ),
                                ),
                                GestureDetector(
                                  onTap: () => _showLegalDocument(
                                    title: 'Chính sách bảo vệ dữ liệu cá nhân',
                                    content:
                                        'Tuân thủ Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 và Nghị định 356/2025/NĐ-CP:\n\n'
                                        '• Dữ liệu thu thập: email, số điện thoại (không bắt buộc), hồ sơ thể trạng/dị ứng (chỉ thu thập khi bạn đồng ý riêng) và vị trí thiết bị (chỉ dùng để gợi ý & chỉ đường, không lưu tọa độ gắn với tài khoản).\n'
                                        '• Bản đồ nền sử dụng dịch vụ OpenStreetMap / CARTO qua flutter_map.\n'
                                        '• Thời gian lưu giữ: đến khi bạn xóa tài khoản; riêng thông tin sức khỏe có thể xóa bất cứ lúc nào trong mục Tài khoản → Xóa thông tin sức khỏe.',
                                  ),
                                  child: Text(
                                    'Xem Chính sách bảo vệ dữ liệu',
                                    style: appFont(fontSize: 11.5, color: kPrimary, fontWeight: FontWeight.w600, decoration: TextDecoration.underline),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    const SizedBox(height: 16),

                    // G. NÚT SUBMIT CHÍNH: [Đăng nhập ->] hoặc [Đăng ký tài khoản ->]
                    PressableScale(
                      enabled: !_loading,
                      child: Container(
                        height: 48,
                        width: double.infinity,
                        decoration: BoxDecoration(
                          gradient: _loading ? null : kAuthCtaGradient,
                          color: _loading ? kAuthCtaTeal.withValues(alpha: 0.5) : null,
                          borderRadius: BorderRadius.circular(24),
                          boxShadow: _loading ? null : kAuthCtaShadow,
                        ),
                        child: FilledButton(
                          style: FilledButton.styleFrom(
                            backgroundColor: Colors.transparent,
                            disabledBackgroundColor: Colors.transparent,
                            shadowColor: Colors.transparent,
                            foregroundColor: Colors.white,
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
                          ),
                          onPressed: _loading ? null : _submit,
                          child: _loading
                              ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                              : Row(
                                  mainAxisAlignment: MainAxisAlignment.center,
                                  children: [
                                    Flexible(
                                      child: Text(
                                        _isRegister ? 'Đăng ký ngay' : 'Đăng nhập',
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                        style: appFont(fontSize: 15, fontWeight: FontWeight.w700, color: Colors.white),
                                      ),
                                    ),
                                    const SizedBox(width: 8),
                                    const Icon(Icons.arrow_forward_rounded, size: 18, color: Colors.white),
                                  ],
                                ),
                        ),
                      ),
                    ),

                  ],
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


// ============================================================================
// NHÓM 6: WIDGET Ô NHẬP LIỆU CHUYÊN BIỆT (AUTH INPUT FIELD)
// ============================================================================
class _AuthInputField extends StatefulWidget {
  final TextEditingController controller;
  final String hintText;
  final IconData prefixIcon;
  final bool obscureText;
  final TextInputType keyboardType;
  final bool hasError;
  final ValueChanged<String>? onChanged;
  final Widget? suffix;
  final FocusNode? focusNode;

  const _AuthInputField({
    required this.controller,
    required this.hintText,
    required this.prefixIcon,
    this.obscureText = false,
    this.keyboardType = TextInputType.text,
    this.hasError = false,
    this.onChanged,
    this.suffix,
    this.focusNode,
  });

  @override
  State<_AuthInputField> createState() => _AuthInputFieldState();
}

class _AuthInputFieldState extends State<_AuthInputField> {
  FocusNode? _internalFocusNode;
  FocusNode get _effectiveFocusNode => widget.focusNode ?? (_internalFocusNode ??= FocusNode());

  @override
  void initState() {
    super.initState();
    _effectiveFocusNode.addListener(_onFocusChange);
  }

  void _onFocusChange() {
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    _effectiveFocusNode.removeListener(_onFocusChange);
    _internalFocusNode?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isFocused = _effectiveFocusNode.hasFocus;
    return Container(
      height: 46,
      padding: const EdgeInsets.symmetric(horizontal: 12),
      decoration: BoxDecoration(
        color: kSurfaceWhite,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(
          color: widget.hasError
              ? kBadgeRed
              : (isFocused ? kPrimary : kBorderStrong),
          width: (widget.hasError || isFocused) ? 1.5 : 1.0,
        ),
      ),
      child: Row(
        children: [
          Icon(widget.prefixIcon, size: 19, color: kTextMuted),
          const SizedBox(width: 10),
          Expanded(
            child: TextField(
              controller: widget.controller,
              focusNode: _effectiveFocusNode,
              obscureText: widget.obscureText,
              keyboardType: widget.keyboardType,
              onChanged: widget.onChanged,
              style: appFont(
                fontSize: 14,
                color: kTextDark,
              ),
              decoration: InputDecoration(
                hintText: widget.hintText,
                hintStyle: appFont(
                  color: kBtnDisabledFg,
                  fontSize: 14,
                ),
                isDense: true,
                filled: false,
                hoverColor: Colors.transparent,
                focusColor: Colors.transparent,
                border: InputBorder.none,
                enabledBorder: InputBorder.none,
                focusedBorder: InputBorder.none,
                errorBorder: InputBorder.none,
                focusedErrorBorder: InputBorder.none,
                disabledBorder: InputBorder.none,
                contentPadding: EdgeInsets.zero,
              ),
            ),
          ),
          if (widget.suffix != null) widget.suffix!,
        ],
      ),
    );
  }
}
