import { AppIcon } from './AppIcon';
import { WeatherForecast } from '../model/ApiModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { ThemePalette, themePalette } from '../theme/ThemePalette';
import { CampusFlowRequestError } from '../utils/AgentFeedback';
import { shanghaiDate } from '../utils/DailyAgenda';
import { validWeather, weatherUsable } from '../utils/EvidencePresentation';

const INITIAL_RETRY_MS = 60_000;
const MAX_RETRY_MS = 300_000;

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
  private loading: boolean = false;
  private retryAtMs: number = 0;
  private retryDelayMs: number = INITIAL_RETRY_MS;

  aboutToAppear(): void {
    this.mounted = true;
    this.refresh();
  }

  aboutToDisappear(): void {
    this.mounted = false;
    this.reset();
  }

  private invalidateRequest(): void {
    this.generation++;
    this.requestedDate = '';
    this.loading = false;
    this.retryAtMs = 0;
    this.retryDelayMs = INITIAL_RETRY_MS;
  }

  private reset(): void {
    this.invalidateRequest();
    this.forecast = null;
    this.refresh();
  }

  private activityChanged(): void {
    if (!this.active) { this.invalidateRequest(); return; }
    this.refresh();
  }

  private refresh(): void {
    if (!this.mounted || !this.active || this.token.length === 0 || this.nowMs <= 0) { return; }
    const date = shanghaiDate(this.nowMs);
    if (this.requestedDate !== date) {
      this.invalidateRequest();
      this.requestedDate = date;
    }
    if (this.loading || this.nowMs < this.retryAtMs || this.hasCurrentForecast()) { return; }
    this.loading = true;
    this.fetch(date, this.generation);
  }

  private scheduleRetry(): void {
    this.retryAtMs = this.nowMs + this.retryDelayMs;
    this.retryDelayMs = Math.min(MAX_RETRY_MS, this.retryDelayMs * 2);
  }

  private async fetch(date: string, generation: number): Promise<void> {
    try {
      const result = await new CampusFlowApi(this.baseUrl, this.token).weather(date);
      if (generation !== this.generation) { return; }
      if (validWeather(result, date)) {
        this.forecast = result;
        if (this.hasCurrentForecast()) {
          this.retryAtMs = 0;
          this.retryDelayMs = INITIAL_RETRY_MS;
          return;
        }
        if (!result.available && result.evidence.some(item => item?.status === 'missing')) {
          this.retryAtMs = Number.POSITIVE_INFINITY;
          return;
        }
      }
      this.scheduleRetry();
    } catch (error) {
      if (generation !== this.generation) { return; }
      if (error instanceof CampusFlowRequestError && (error.statusCode === 401 || error.statusCode === 403)) {
        this.retryAtMs = Number.POSITIVE_INFINITY;
      } else {
        this.scheduleRetry();
      }
    } finally {
      if (generation === this.generation) { this.loading = false; }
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
      }.padding({ left: 10, right: 10, top: 5, bottom: 5 })
        .backgroundColor(this.palette.surface).borderRadius(99)
        .border({ width: 0.5, color: this.palette.line })
        .shadow({ radius: 8, color: this.palette.shadowSoft, offsetX: 0, offsetY: 2 })
        .accessibilityText(`今日预报气温：${this.temperatures()}`)
    }
  }
}
