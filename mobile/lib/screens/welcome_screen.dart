import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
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
  int _activeDot = 0;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: Container(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [
              Color(0xFFE2F3F1),
              Color(0xFFF0F9F8),
              Colors.white,
            ],
            stops: [0.0, 0.45, 1.0],
          ),
        ),
        child: SafeArea(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 16.0),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.center,
              children: [
                const SizedBox(height: 20),
                // Tiêu đề nghệ thuật "Tìm Quán Ăn" (Screen 1 chuẩn Mockup)
                StaggeredFadeSlide(
                  index: 0,
                  child: RichText(
                    textAlign: TextAlign.center,
                    text: TextSpan(
                      children: [
                        TextSpan(
                          text: tr('welcome_find'),
                          style: GoogleFonts.nunito(
                            fontSize: 32,
                            fontWeight: FontWeight.w900,
                            color: const Color(0xFF0F2423),
                            letterSpacing: -0.5,
                          ),
                        ),
                        TextSpan(
                          text: tr('welcome_places'),
                          style: GoogleFonts.playfairDisplay(
                            fontSize: 48,
                            fontWeight: FontWeight.w900,
                            fontStyle: FontStyle.italic,
                            color: kPrimaryTeal,
                            letterSpacing: -0.5,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                StaggeredFadeSlide(
                  index: 1,
                  child: Text(
                    tr('welcome_tagline'),
                    textAlign: TextAlign.center,
                    style: GoogleFonts.nunito(
                      fontSize: 16.5,
                      fontWeight: FontWeight.w700,
                      color: const Color(0xFF134E48),
                      height: 1.3,
                    ),
                  ),
                ),
                const Spacer(),
                // Minh họa Bát Mì / Phở Thơm Lừng
                StaggeredFadeSlide(
                  index: 2,
                  child: Center(
                    child: Stack(
                      alignment: Alignment.center,
                      children: [
                        Container(
                          width: 260,
                          height: 260,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: const Color(0xFFC7ECE6).withAlpha(80),
                          ),
                        ),
                        const FloatingIdleMotion(
                          offsetY: 5.0,
                          minScale: 0.99,
                          maxScale: 1.03,
                          child: NoodleBowlArt(size: 240),
                        ),
                      ],
                    ),
                  ),
                ),
                const Spacer(),
                // Dấu chấm phân trang (3 dots)
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: List.generate(3, (index) {
                    final isActive = index == _activeDot;
                    return GestureDetector(
                      onTap: () => setState(() => _activeDot = index),
                      child: AnimatedContainer(
                        duration: const Duration(milliseconds: 250),
                        margin: const EdgeInsets.symmetric(horizontal: 4),
                        width: isActive ? 20 : 8,
                        height: 8,
                        decoration: BoxDecoration(
                          color: isActive ? kPrimaryTeal : const Color(0xFFCBD5E1),
                          borderRadius: BorderRadius.circular(4),
                        ),
                      ),
                    );
                  }),
                ),
                const SizedBox(height: 32),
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
                          backgroundColor: kPrimaryTeal,
                          foregroundColor: Colors.white,
                          elevation: 0,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(28),
                          ),
                        ),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Text(
                              tr('btn_get_started'),
                              style: GoogleFonts.nunito(
                                fontSize: 16.5,
                                fontWeight: FontWeight.w800,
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
                          foregroundColor: kPrimaryTeal,
                          backgroundColor: const Color(0xFFF0FDF4),
                          side: const BorderSide(color: Color(0xFFD1FAE5), width: 1.2),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(28),
                          ),
                        ),
                        child: Text(
                          tr('btn_login'),
                          style: GoogleFonts.nunito(
                            fontSize: 16,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 16),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
