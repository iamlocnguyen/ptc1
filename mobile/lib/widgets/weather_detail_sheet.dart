import 'package:flutter/material.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../widgets/app_animations.dart';

/// Bottom sheet hiển thị thông số thời tiết chi tiết và dự báo từng giờ (Open-Meteo).
class WeatherDetailSheet extends StatelessWidget {
  final CurrentWeather weather;

  const WeatherDetailSheet({
    super.key,
    required this.weather,
  });

  /// Mở sheet chi tiết thời tiết theo phong cách Editorial ấm áp (`DEC-015`).
  static Future<void> show(
    BuildContext context, {
    required CurrentWeather weather,
  }) {
    return showEditorialSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => WeatherDetailSheet(weather: weather),
    );
  }

  String _formatHourLabel(String rawIso) {
    if (rawIso.isEmpty) return '--:--';
    final parsed = DateTime.tryParse(rawIso);
    if (parsed != null) {
      final hh = parsed.hour.toString().padLeft(2, '0');
      final mm = parsed.minute.toString().padLeft(2, '0');
      return '$hh:$mm';
    }
    final tIdx = rawIso.indexOf('T');
    if (tIdx >= 0 && rawIso.length >= tIdx + 6) {
      return rawIso.substring(tIdx + 1, tIdx + 6);
    }
    return rawIso;
  }

  IconData _iconForWmo(int code, String desc, String rawIso) {
    final lower = desc.toLowerCase();
    final parsed = DateTime.tryParse(rawIso);
    final isNight = parsed != null && (parsed.hour >= 18 || parsed.hour < 6);
    if (code >= 95 || lower.contains('dông')) return Icons.thunderstorm_rounded;
    if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82) || lower.contains('mưa')) {
      return Icons.umbrella_rounded;
    }
    if (code == 45 || code == 48 || lower.contains('sương')) return Icons.foggy;
    if (code == 2 || code == 3 || lower.contains('mây')) return Icons.cloud_rounded;
    return isNight ? Icons.nightlight_round : Icons.wb_sunny_rounded;
  }

  String _providerLabel() {
    switch (weather.provider) {
      case 'open-meteo':
        return 'Open-Meteo';
      case 'openweathermap':
        return 'OpenWeatherMap';
      default:
        return tr('weather_source_fallback');
    }
  }

  @override
  Widget build(BuildContext context) {
    final descText = weather.description.trim().isNotEmpty
        ? DisplayFormat.weatherDescription(weather.description)
        : tr('wx.troi_dep');
    final maxHeight = MediaQuery.sizeOf(context).height * 0.88;

    return Container(
      key: const ValueKey('weather_detail_sheet'),
      constraints: BoxConstraints(maxHeight: maxHeight),
      decoration: const BoxDecoration(
        color: kSurfaceWhite,
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      child: SafeArea(
        top: false,
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 10, 20, 18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Center(
                child: Container(
                  width: 40,
                  height: 4,
                  decoration: BoxDecoration(
                    color: kBorderColor,
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          tr('weather_detail_title'),
                          style: const TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                          ),
                        ),
                        if (weather.locationName != null && weather.locationName!.trim().isNotEmpty)
                          Padding(
                            padding: const EdgeInsets.only(top: 2),
                            child: Text(
                              weather.locationName!,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 13,
                                color: kTextSecondary,
                              ),
                            ),
                          ),
                      ],
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: kAmberSoftBg,
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(color: kPriceTagBorder),
                    ),
                    child: Text(
                      _providerLabel(),
                      style: const TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w600,
                        color: kPrimaryDark,
                      ),
                    ),
                  ),
                  const SizedBox(width: 6),
                  SizedBox(
                    width: 44,
                    height: 44,
                    child: IconButton(
                      key: const ValueKey('weather_detail_close_btn'),
                      onPressed: () => Navigator.of(context).pop(),
                      icon: const Icon(Icons.close_rounded, color: kTextDark),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: kAmberSoftBg,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: kPriceTagBorder),
                ),
                child: Row(
                  children: [
                    Text(
                      '${weather.temperature.round()}°C',
                      style: const TextStyle(
                        fontSize: 34,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                        letterSpacing: -0.6,
                      ),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            descText,
                            style: const TextStyle(
                              fontSize: 15,
                              fontWeight: FontWeight.w700,
                              color: kTextDark,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            '${tr('weather_feels_like')}: ${weather.feelsLike != null ? '${weather.feelsLike!.round()}°C' : '—'}',
                            style: const TextStyle(
                              fontSize: 13,
                              color: kTextSecondary,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              Wrap(
                spacing: 10,
                runSpacing: 10,
                children: [
                  _MetricChip(
                    icon: Icons.water_drop_outlined,
                    label: tr('weather_humidity'),
                    value: weather.humidity != null ? '${weather.humidity}%' : '—',
                  ),
                  _MetricChip(
                    icon: Icons.umbrella_outlined,
                    label: tr('weather_rain_chance'),
                    value: weather.precipitationProbability != null
                        ? '${weather.precipitationProbability}%'
                        : '—',
                  ),
                  _MetricChip(
                    icon: Icons.grain_rounded,
                    label: tr('weather_precipitation'),
                    value: weather.precipitation != null
                        ? '${weather.precipitation!.toStringAsFixed(1)} mm'
                        : '—',
                  ),
                  _MetricChip(
                    icon: Icons.air_rounded,
                    label: tr('weather_wind'),
                    value: weather.windSpeedKmh != null
                        ? '${weather.windSpeedKmh!.toStringAsFixed(1)} km/h'
                        : '—',
                  ),
                  _MetricChip(
                    icon: Icons.wb_sunny_outlined,
                    label: tr('weather_uv'),
                    value: weather.uvIndex != null
                        ? weather.uvIndex!.toStringAsFixed(1)
                        : '—',
                  ),
                  _MetricChip(
                    icon: Icons.cloud_outlined,
                    label: tr('weather_cloud_cover'),
                    value: weather.cloudCover != null ? '${weather.cloudCover}%' : '—',
                  ),
                ],
              ),
              const SizedBox(height: 18),
              Text(
                tr('weather_hourly_title'),
                style: const TextStyle(
                  fontSize: 15,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                ),
              ),
              const SizedBox(height: 10),
              if (weather.hourlyForecast.isEmpty)
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: kScaffoldBg,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: kBorderColor),
                  ),
                  child: Text(
                    tr('weather_hourly_empty'),
                    style: const TextStyle(fontSize: 13, color: kTextSecondary),
                  ),
                )
              else
                SizedBox(
                  height: 122,
                  child: ListView.separated(
                    scrollDirection: Axis.horizontal,
                    itemCount: weather.hourlyForecast.length,
                    separatorBuilder: (_, __) => const SizedBox(width: 10),
                    itemBuilder: (context, index) {
                      final point = weather.hourlyForecast[index];
                      return Container(
                        width: 84,
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 10),
                        decoration: BoxDecoration(
                          color: kScaffoldBg,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: kBorderColor),
                        ),
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text(
                              _formatHourLabel(point.time),
                              style: const TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: kTextSecondary,
                              ),
                            ),
                            Icon(
                              _iconForWmo(point.weatherCode, point.description, point.time),
                              size: 22,
                              color: kPrimary,
                            ),
                            Text(
                              '${point.temperature.round()}°C',
                              style: const TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w700,
                                color: kTextDark,
                              ),
                            ),
                            Text(
                              point.precipitationProbability != null
                                  ? '💧 ${point.precipitationProbability}%'
                                  : '—',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 11,
                                color: kTextSecondary,
                              ),
                            ),
                          ],
                        ),
                      );
                    },
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _MetricChip extends StatelessWidget {
  final IconData icon;
  final String label;
  final String value;

  const _MetricChip({
    required this.icon,
    required this.label,
    required this.value,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: kScaffoldBg,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: kBorderColor),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 17, color: kPrimary),
          const SizedBox(width: 8),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                label,
                style: const TextStyle(fontSize: 11, color: kTextSecondary),
              ),
              Text(
                value,
                style: const TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
