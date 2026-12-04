import { AppIcon } from './AppIcon';
import { WeatherForecast } from '../model/ApiModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { ThemePalette, themePalette } from '../theme/ThemePalette';
import { shanghaiDate } from '../utils/DailyAgenda';
import { validWeather, weatherUsable } from '../utils/EvidencePresentation';

@Component
export struct TodayWeatherBadge {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('reset') @Prop baseUrl: string = '';
  @Watch('reset') @Prop token: string = '';
  @Watch('reset') @Prop accountScope: string = '';
  @Watch('activityChanged') @Prop active: boolean = false;
  @Watch('refresh') @Prop nowMs: number = 0;
  @State private forecast: WeatherForecast | null = null;
  private mounted: boolean = false;
  private generation: number = 0;
  private requestedDate: string = '';

  aboutToAppear(): void {
    this.mounted = true;
    this.refresh();
  }

  aboutToDisappear(): void {
    this.mounted = false;
    this.reset();
  }

  private reset(): void {
    this.generation++;
    this.requestedDate = '';
    this.forecast = null;
    this.refresh();
  }

  private activityChanged(): void {
    if (!this.active) { this.generation++; this.requestedDate = ''; return; }
    this.refresh();
  }

  private refresh(): void {
    if (!this.mounted || !this.active || this.token.length === 0 || this.nowMs <= 0) { return; }
    const date = shanghaiDate(this.nowMs);
    if (this.requestedDate === date || this.hasCurrentForecast()) { return; }
    this.requestedDate = date;
    this.fetch(date, ++this.generation);
  }

  private async fetch(date: string, generation: number): Promise<void> {
    try {
      const result = await new CampusFlowApi(this.baseUrl, this.token).weather(date);
      if (this.mounted && this.active && generation === this.generation && validWeather(result, date)) {
        this.forecast = result;
      }
    } catch {
      // Weather is optional on Today. The campus page owns the full forecast and retry.
    }
  }

  private hasCurrentForecast(): boolean {
    const forecast = this.forecast;
    return forecast !== null && forecast.date === shanghaiDate(this.nowMs) && weatherUsable(forecast, this.nowMs) &&
      forecast.temperature_min_c !== null && forecast.temperature_max_c !== null;
  }

  private temperatures(): string {
    const forecast = this.forecast;
    if (forecast === null || forecast.temperature_min_c === null || forecast.temperature_max_c === null) { return ''; }
    return `${Math.round(forecast.temperature_min_c)}° / ${Math.round(forecast.temperature_max_c)}°`;
  }

  build() {
    if (this.hasCurrentForecast()) {
      Row({ space: 5 }) {
        AppIcon({ name: this.forecast?.condition === '晴' ? 'sun' : 'cloud', iconSize: 15,
          color: this.forecast?.condition === '晴' ? this.palette.warning : this.palette.accent })
        Text(this.temperatures()).fontSize(13).fontWeight(FontWeight.Medium).fontColor(this.palette.secondary)
          .maxLines(1)
      }.padding({ left: 8, right: 8, top: 4, bottom: 4 })
        .backgroundColor(this.palette.surface).borderRadius(14)
        .accessibilityText(`今日预报气温：${this.temperatures()}`)
    }
  }
}
