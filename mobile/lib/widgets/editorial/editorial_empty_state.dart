import 'package:flutter/material.dart';
import '../../theme/app_colors.dart';
import '../app_animations.dart';

/// Trạng thái trống (Empty State) chuẩn Editorial tối giản, tinh tế — có nhịp nổi dịu và vào cảnh mượt.
class EditorialEmptyState extends StatelessWidget {
  final IconData icon;
  final String title;
  final String subtitle;
  final String? actionLabel;
  final VoidCallback? onAction;

  const EditorialEmptyState({
    super.key,
    required this.icon,
    required this.title,
    required this.subtitle,
    this.actionLabel,
    this.onAction,
  });

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 32),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 340),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              StaggeredFadeSlide(
                index: 0,
                child: FloatingIdleMotion(
                  offsetY: 3.5,
                  minScale: 1.0,
                  maxScale: 1.04,
                  child: Container(
                    width: 64,
                    height: 64,
                    decoration: BoxDecoration(
                      color: kTealSoftBg,
                      shape: BoxShape.circle,
                      border: Border.all(color: kTealAccentBorder, width: 1),
                    ),
                    alignment: Alignment.center,
                    child: Icon(icon, size: 28, color: kPrimary),
                  ),
                ),
              ),
              const SizedBox(height: 18),
              StaggeredFadeSlide(
                index: 1,
                child: Text(
                  title,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.w700,
                    color: kTextDark,
                    letterSpacing: -0.2,
                  ),
                ),
              ),
              const SizedBox(height: 8),
              StaggeredFadeSlide(
                index: 2,
                child: Text(
                  subtitle,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 13.5,
                    color: kTextSecondary,
                    height: 1.45,
                  ),
                ),
              ),
              if (actionLabel != null && onAction != null) ...[
                const SizedBox(height: 20),
                StaggeredFadeSlide(
                  index: 3,
                  child: PressableScale(
                    scale: 0.96,
                    child: FilledButton(
                      onPressed: onAction,
                      style: FilledButton.styleFrom(
                        backgroundColor: kPrimary,
                        foregroundColor: Colors.white,
                        padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 13),
                        shape: const StadiumBorder(),
                      ),
                      child: Text(
                        actionLabel!,
                        style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
                      ),
                    ),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
