import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
import '../l10n/app_language.dart';
import '../painters/app_illustrations.dart';
import '../theme/app_colors.dart';
import '../widgets/app_animations.dart';

/// Screen 1 trong thiết kế: Màn hình Chào Mừng / Bắt đầu (Welcome & Onboarding Landing)
class WelcomeScreen extends StatefulWidget {
  final VoidCallback? onStart;
  final VoidCallback? onLogin;

  const WelcomeScreen({
    super.key,
    this.onStart,
    this.onLogin,
  });

  @override
  State<WelcomeScreen> createState() => _WelcomeScreenState();
}

class _WelcomeScreenState extends State<WelcomeScreen> {
  static const int _slideCount = 3;
  int _activeDot = 0;

  void _selectSlide(int index) {
    final clamped = index.clamp(0, _slideCount - 1);
    if (clamped == _activeDot) return;
    setState(() => _activeDot = clamped);
  }

  Widget _buildSlideTitle(int slide, bool isVi) {
    switch (slide) {
      case 1:
        return RichText(
          textAlign: TextAlign.center,
          text: TextSpan(
            children: [
              TextSpan(
                text: isVi ? 'Ăn Chuẩn\n' : 'Eat Right\n',
                style: appFont(
                  fontSize: 32,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                  letterSpacing: 0,
                ),
              ),
              TextSpan(
                text: isVi ? 'Thời Tiết' : 'For Weather',
                style: appFont(
                  fontSize: 32,
                  fontWeight: FontWeight.w700,
                  fontStyle: FontStyle.italic,
                  color: kAmberGold,
                  letterSpacing: 0,
                ),
              ),
            ],
          ),
        );
      case 2:
        return RichText(
          textAlign: TextAlign.center,
          text: TextSpan(
            children: [
              TextSpan(
                text: isVi ? 'Khám Phá\n' : 'Explore\n',
                style: appFont(
                  fontSize: 32,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                  letterSpacing: 0,
                ),
              ),
              TextSpan(
                text: isVi ? 'Đúng Gu' : 'Your Taste',
                style: appFont(
                  fontSize: 32,
                  fontWeight: FontWeight.w700,
                  fontStyle: FontStyle.italic,
                  color: kPrimary,
                  letterSpacing: 0,
                ),
              ),
            ],
          ),
        );
      case 0:
      default:
        return RichText(
          textAlign: TextAlign.center,
          text: TextSpan(
            children: [
              TextSpan(
                text: tr('welcome_find'),
                style: appFont(
                  fontSize: 32,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                  letterSpacing: -0.5,
                ),
              ),
              TextSpan(
                text: tr('welcome_places'),
                style: appFont(
                  fontSize: 48,
                  fontWeight: FontWeight.w700,
                  fontStyle: FontStyle.italic,
                  color: kPrimary,
                  letterSpacing: -0.5,
                ),
              ),
            ],
          ),
        );
    }
  }

  String _slideTagline(int slide, bool isVi) {
    switch (slide) {
      case 1:
        return isVi
            ? 'Gợi ý món nóng hổi hay mát lạnh\ntheo nắng mưa Gia Lâm.'
            : 'Smart warm or refreshing picks\nfor every local forecast.';
      case 2:
        return isVi
            ? 'Bản đồ quanh trường, khẩu vị riêng\nvà ngân sách sinh viên.'
            : 'Campus map discovery, nutrition goals\nand student-friendly budgets.';
      case 0:
      default:
        return tr('welcome_tagline');
    }
  }

  Widget _buildSlideArtwork(int slide) {
    switch (slide) {
      case 1:
        return const WeatherSunCloudArt(width: 196, height: 178);
      case 2:
        return const AnimeHealthyGirlArt(size: 210);
      case 0:
      default:
        return const NoodleBowlArt(size: 240);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isVi = AppLanguage.instance.isVietnamese;
    return Scaffold(
      backgroundColor: kScaffoldBg,
      body: Container(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [
              kPrimarySoft.withValues(alpha: 0.72),
              kScaffoldBg,
              kSurfaceWhite,
            ],
            stops: const [0.0, 0.45, 1.0],
          ),
        ),
        child: SafeArea(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 16.0),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.center,
              children: [
                const SizedBox(height: 16),
                // Tiêu đề nghệ thuật (chuyển mượt theo dot đang chọn)
                StaggeredFadeSlide(
                  index: 0,
                  child: AnimatedDirectionalSwitcher(
                    index: _activeDot,
                    child: _buildSlideTitle(_activeDot, isVi),
                  ),
                ),
                const SizedBox(height: 12),
                StaggeredFadeSlide(
                  index: 1,
                  child: AnimatedDirectionalSwitcher(
                    index: _activeDot,
                    child: Text(
                      _slideTagline(_activeDot, isVi),
                      textAlign: TextAlign.center,
                      style: appFont(
                        fontSize: 16,
                        fontWeight: FontWeight.w600,
                        color: kTextSecondary,
                        height: 1.35,
                      ),
                    ),
                  ),
                ),
                const Spacer(),
                // Minh họa chuyển động theo slide (giữ NoodleBowlArt ở slide 0)
                Flexible(
                  flex: 6,
                  child: StaggeredFadeSlide(
                    index: 2,
                    child: Center(
                      child: FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Stack(
                          alignment: Alignment.center,
                          children: [
                            Container(
                              width: 256,
                              height: 256,
                              decoration: BoxDecoration(
                                shape: BoxShape.circle,
                                color: kPrimarySoft,
                                border: Border.all(color: kBorderColor, width: 1.2),
                              ),
                            ),
                            FloatingIdleMotion(
                              offsetY: 5.0,
                              minScale: 0.99,
                              maxScale: 1.03,
                              child: AnimatedDirectionalSwitcher(
                                index: _activeDot,
                                child: _buildSlideArtwork(_activeDot),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
                const Spacer(),
                // Dấu chấm phân trang (3 dots thật sự đổi slide)
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: List.generate(_slideCount, (index) {
                    final isActive = index == _activeDot;
                    return GestureDetector(
                      key: ValueKey('welcome_dot_$index'),
                      behavior: HitTestBehavior.opaque,
                      onTap: () => _selectSlide(index),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 8),
                        child: AnimatedContainer(
                          duration: context.motion(const Duration(milliseconds: 220)),
                          curve: AppAnimationConfig.entranceCurve,
                          width: isActive ? 22 : 8,
                          height: 8,
                          decoration: BoxDecoration(
                            color: isActive ? kPrimary : kBorderStrong,
                            borderRadius: BorderRadius.circular(4),
                          ),
                        ),
                      ),
                    );
                  }),
                ),
                const SizedBox(height: 24),
                // Nút "Bắt đầu ngay"
                StaggeredFadeSlide(
                  index: 3,
                  child: PressableScale(
                    child: SizedBox(
                      width: double.infinity,
                      height: 54,
                      child: ElevatedButton(
                        onPressed: widget.onStart ?? () => Navigator.of(context).pushReplacementNamed('/home'),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: kBtnPrimaryBg,
                          foregroundColor: kBtnPrimaryFg,
                          elevation: 0,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(28),
                          ),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Flexible(
                              child: Text(
                                tr('btn_get_started'),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: appFont(
                                  fontSize: 16,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                            ),
                            const SizedBox(width: 8),
                            const Icon(Icons.arrow_forward_rounded, size: 20),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                // Nút "Đăng nhập"
                StaggeredFadeSlide(
                  index: 4,
                  child: PressableScale(
                    child: SizedBox(
                      width: double.infinity,
                      height: 50,
                      child: OutlinedButton(
                        onPressed: widget.onLogin ?? () => Navigator.of(context).pushReplacementNamed('/home'),
                        style: OutlinedButton.styleFrom(
                          foregroundColor: kBtnSecondaryFg,
                          backgroundColor: kBtnSecondaryBg,
                          side: const BorderSide(color: kBtnSecondaryBorder, width: 1.2),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(28),
                          ),
                        ),
                        child: Text(
                          tr('btn_login'),
                          style: appFont(
                            fontSize: 16,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 12),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
