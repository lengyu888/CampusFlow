import { UserProfile, WeatherForecast } from '../model/ApiModels';
import { AppIcon } from '../components/AppIcon';
import { AppActionRow } from '../components/AppActionRow';
import { AppSectionHeader } from '../components/AppSectionHeader';
import { AppTheme } from '../theme/AppTheme';
import { MobileRootLayout } from '../theme/MobileRootLayout';
import { ThemePalette, themePalette } from '../theme/ThemePalette';
import { EvidencePanel } from '../components/EvidencePanel';
import { CampusKnowledgePanel } from '../components/CampusKnowledgePanel';
import { InfoDisclosure } from '../components/InfoDisclosure';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { shanghaiDate } from '../utils/DailyAgenda';
import { validWeather, weatherUsable } from '../utils/EvidencePresentation';

// Shared entry shell. Each entry opens the existing native feature page.
@Component
export struct CampusPage {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('profileChanged') @Prop user: UserProfile;
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Watch('activeChanged') @Prop active: boolean = true;
  @State private knowledgeExpanded: boolean = false;
  @State private weatherExpanded: boolean = false;
  @State private forecast: WeatherForecast | null = null;
  @State private weatherLoading: boolean = false;
  @State private weatherError: string = '';
  @State private now: number = Date.now();
  private pageActive: boolean = false;
  private weatherRevision: number = 0;
  private clock: number = -1;
  private weatherCampus: string = '';
  private presentationScope: string = '';
  onOpenTimetable: () => void = () => {};
  onOpenRoute: () => void = () => {};
  onOpenServices: () => void = () => {};
  onOpenSkills: () => void = () => {};
  onOpenCountdowns: () => void = () => {};
  onOpenHabits: () => void = () => {};
  onOpenGrades: () => void = () => {};
  onOpenRecall: () => void = () => {};
  onOpenProfile: () => void = () => {};
  onOpenAgent: (prompt: string) => void = () => {};
  private scroller: Scroller = new Scroller();

  aboutToAppear(): void { this.pageActive = true; this.presentationScope = this.campusIdentity(); this.activeChanged(); }
  aboutToDisappear(): void { this.pageActive = false; this.invalidateWeather(); }

  private invalidateWeather(): void {
    this.weatherRevision++;
    this.weatherLoading = false;
    if (this.clock >= 0) { clearInterval(this.clock); this.clock = -1; }
  }

  private activeChanged(): void {
    this.invalidateWeather();
    this.now = Date.now();
    if (!this.active || !this.pageActive) { return; }
    this.clock = setInterval(() => { if (this.pageActive && this.active) { this.now = Date.now(); } }, 30000);
    if (this.weatherCampus !== this.campusIdentity()) { this.forecast = null; this.weatherError = ''; }
    if (this.forecast === null || this.forecast.date !== shanghaiDate(this.now) || !weatherUsable(this.forecast, this.now)) {
      this.loadWeather();
    }
  }

  private campusIdentity(): string { return `${this.user.user_id}|${this.user.school ?? ''}|${this.user.campus ?? ''}`; }
  private profileChanged(): void {
    const scope = this.campusIdentity();
    if (this.presentationScope !== scope) { this.knowledgeExpanded = false; this.weatherExpanded = false; this.presentationScope = scope; }
    if (this.weatherCampus !== scope) { this.activeChanged(); }
  }
  private connectionChanged(): void {
    this.knowledgeExpanded = false; this.weatherExpanded = false;
    this.forecast = null;
    this.weatherError = '';
    this.weatherCampus = '';
    this.activeChanged();
  }

  private currentWeather(revision: number, token: string, baseUrl: string, campus: string): boolean {
    return this.pageActive && this.active && revision === this.weatherRevision && token === this.token &&
      baseUrl === this.baseUrl && campus === this.campusIdentity();
  }

  private async loadWeather(): Promise<void> {
    if (!this.pageActive || !this.active) { return; }
    const revision = ++this.weatherRevision;
    const token = this.token;
    const baseUrl = this.baseUrl;
    const campus = this.campusIdentity();
    const date = shanghaiDate(Date.now());
    this.weatherLoading = true;
    this.weatherError = '';
    try {
      const result = await new CampusFlowApi(baseUrl, token).weather(date);
      if (!this.currentWeather(revision, token, baseUrl, campus)) { return; }
      if (!validWeather(result, date)) { throw new Error('invalid weather'); }
      this.forecast = result;
      this.weatherCampus = campus;
      this.now = Date.now();
    } catch {
      if (this.currentWeather(revision, token, baseUrl, campus)) {
        this.weatherError = '本次天气查询未完成，请检查连接后重试。';
      }
    } finally {
      if (this.currentWeather(revision, token, baseUrl, campus)) { this.weatherLoading = false; }
    }
  }

  private currentForecast(): boolean {
    return this.forecast !== null && this.weatherError.length === 0 &&
      this.forecast.date === shanghaiDate(this.now) && weatherUsable(this.forecast, this.now);
  }

  private weatherSummary(): string {
    if (this.weatherLoading) { return '正在读取预报…'; }
    const forecast = this.forecast;
    if (forecast === null) { return this.weatherError.length > 0 ? '预报读取失败' : '尚未读取'; }
    if (!forecast.available) { return this.weatherError.length > 0 ? '预报读取失败' : '暂无预报'; }
    if (!this.currentForecast()) { return '上次预报 · 待更新'; }
    return `${forecast.condition} · ${forecast.temperature_min_c}–${forecast.temperature_max_c} °C`;
  }

  private campusLabel(): string {
    const school = (this.user.school ?? '').trim();
    const campus = (this.user.campus ?? '').trim();
    return school.length > 0 && campus.length > 0 ? `${school} · ${campus}` : school || campus || '尚未设置学校和校区';
  }

  @Builder
  private WeatherRow() {
    Column() {
      AppActionRow({ icon: this.currentForecast() && this.forecast?.condition === '晴' ? 'sun' : 'cloud',
        title: '今日天气', subtitle: this.weatherSummary(), iconTint: this.palette.quiet,
        detail: this.weatherExpanded ? '收起' : '详情', chevron: false,
        onAction: () => animateTo({ duration: AppTheme.motion(160), curve: Curve.EaseInOut }, () => {
          this.weatherExpanded = !this.weatherExpanded;
        }) })
      if (this.weatherExpanded) {
        Column({ space: 6 }) {
          if (this.weatherError.length > 0) {
            Text(this.weatherError).fontSize(this.palette.metaSize).fontColor(this.palette.warning)
              .width('100%').wordBreak(WordBreak.BREAK_WORD)
          }
          if (!this.weatherLoading && this.forecast !== null) {
            Text(`${this.forecast.location_label} · ${this.forecast.date}`)
              .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
            if (this.forecast.available) {
              if (!this.currentForecast()) {
                Text(`上次预报 · ${this.forecast.condition} · ${this.forecast.temperature_min_c}–${this.forecast.temperature_max_c} °C`)
                  .fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%').wordBreak(WordBreak.BREAK_WORD)
              }
              Text(`降水概率 ${this.forecast.precipitation_probability}%`)
                .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
            }
            if (this.forecast.evidence.length > 0) {
              EvidencePanel({ evidence: this.forecast.evidence, active: this.active, initiallyExpanded: true })
            } else {
              Text('暂未提供预报来源').fontSize(this.palette.metaSize).fontColor(this.palette.quiet).width('100%')
            }
          }
          Button('刷新预报').constraintSize({ minHeight: MobileRootLayout.controlHeight }).fontSize(this.palette.metaSize)
            .fontColor(this.palette.rootPrimary).padding({ left: 12, right: 12 })
            .backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius).enabled(!this.weatherLoading)
            .onClick(() => this.loadWeather())
        }.width('100%').alignItems(HorizontalAlign.Start)
          .padding({ left: 16, right: 16, bottom: 12 })
      }
    }.width('100%').alignItems(HorizontalAlign.Start)
  }

  @Builder
  private CampusHeader() {
    Column({ space: 4 }) {
      Text('校园').fontSize(MobileRootLayout.titleSize).fontWeight(FontWeight.Bold).fontColor(this.palette.ink)
      Text(this.campusLabel()).fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
        .width('100%').wordBreak(WordBreak.BREAK_WORD)
    }.width('100%').alignItems(HorizontalAlign.Start)
  }

  @Builder
  private NavigationCard() {
    Button({ type: ButtonType.Normal }) {
      Row({ space: 14 }) {
        Row() {
          AppIcon({ name: 'route', iconSize: 25, color: this.palette.rootPrimary })
        }.width(48).height(48).justifyContent(FlexAlign.Center)
          .backgroundColor('#FFFFFF').borderRadius(15)
        Column({ space: 4 }) {
          Text('校园导航').fontSize(21).fontWeight(FontWeight.Bold).fontColor('#FFFFFF')
            .width('100%').textAlign(TextAlign.Start)
          Text('查找地点与真实路网步行路线').fontSize(this.palette.metaSize).fontColor('#EBFFFFFF')
            .width('100%').textAlign(TextAlign.Start).wordBreak(WordBreak.BREAK_WORD)
        }.layoutWeight(1).alignItems(HorizontalAlign.Start)
        Row() {
          AppIcon({ name: 'chevron', iconSize: 14, color: '#FFFFFF' })
        }.width(30).height(30).justifyContent(FlexAlign.Center).backgroundColor('#24FFFFFF').borderRadius(15)
      }.width('100%')
    }.width('100%').constraintSize({ minHeight: 92 }).padding(18)
      .linearGradient({ angle: 118, colors: [[this.palette.rootPrimary, 0], [this.palette.accent, 1]] })
      .borderRadius(24).shadow({ radius: 18, color: this.palette.shadowRaised, offsetX: 0, offsetY: 5 })
      .clickEffect({ level: ClickEffectLevel.LIGHT, scale: 0.98 })
      .accessibilityText('校园导航，查找地点与步行路线').onClick(() => this.onOpenRoute())
  }

  build() {
    Scroll(this.scroller) {
      Column({ space: MobileRootLayout.sectionGap }) {
        this.CampusHeader()
        this.NavigationCard()
        Column({ space: 6 }) {
          AppSectionHeader({ title: '学习工具' })
          Column() {
            AppActionRow({ icon: 'clock', title: '倒数日', subtitle: '考试、截止和重要日子还有几天',
              divider: true, onAction: () => this.onOpenCountdowns() })
            AppActionRow({ icon: 'check', iconBackground: this.palette.successSoft, iconTint: this.palette.success,
              title: '习惯打卡', subtitle: '每日打卡与连续天数', divider: true, onAction: () => this.onOpenHabits() })
            AppActionRow({ icon: 'sparkles', iconBackground: this.palette.courseSoft, iconTint: this.palette.courseInk,
              title: '成绩与 GPA', subtitle: '学分加权绩点、均分与目标测算', divider: true,
              onAction: () => this.onOpenGrades() })
            AppActionRow({ icon: 'history', iconBackground: this.palette.warningSoft, iconTint: this.palette.warning,
              title: '回忆卡', subtitle: '下课记一问，按遗忘曲线回来考你', onAction: () => this.onOpenRecall() })
          }.width('100%').backgroundColor(this.palette.surface).borderRadius(MobileRootLayout.surfaceRadius)
            .border({ width: 0.5, color: this.palette.line })
            .shadow({ radius: 12, color: this.palette.shadowSoft, offsetX: 0, offsetY: 2 }).clip(true)
        }.width('100%').alignItems(HorizontalAlign.Start)
        Column({ space: 6 }) {
          AppSectionHeader({ title: '服务与资料' })
          Column() {
            AppActionRow({ icon: 'classroom', iconBackground: this.palette.accentSoft,
              title: '校园实时服务', subtitle: '空闲教室、电费、图书馆与校园卡',
              divider: true, onAction: () => this.onOpenServices() })
            AppActionRow({ icon: 'book', iconBackground: this.palette.courseSoft, iconTint: this.palette.courseInk,
              title: '校园指南', subtitle: '浏览与查询校方资料',
              detail: this.knowledgeExpanded ? '收起' : '展开', chevron: false,
              onAction: () => animateTo({ duration: AppTheme.motion(160), curve: Curve.EaseInOut }, () => {
                this.knowledgeExpanded = !this.knowledgeExpanded;
              }) })
            CampusKnowledgePanel({ baseUrl: this.baseUrl, token: this.token, campusScope: this.campusIdentity(), active: this.active && this.knowledgeExpanded })
              .visibility(this.knowledgeExpanded ? Visibility.Visible : Visibility.None)
          }.width('100%').backgroundColor(this.palette.surface).borderRadius(MobileRootLayout.surfaceRadius)
            .border({ width: 0.5, color: this.palette.line })
            .shadow({ radius: 12, color: this.palette.shadowSoft, offsetX: 0, offsetY: 2 }).clip(true)
        }.width('100%').alignItems(HorizontalAlign.Start)
        Column({ space: 6 }) {
          AppSectionHeader({ title: '扩展与天气' })
          Column() {
            AppActionRow({ icon: 'skills', title: '能力管理', divider: true, onAction: () => this.onOpenSkills() })
            this.WeatherRow()
          }.width('100%').backgroundColor(this.palette.surface).borderRadius(MobileRootLayout.surfaceRadius)
            .border({ width: 0.5, color: this.palette.line })
            .shadow({ radius: 12, color: this.palette.shadowSoft, offsetX: 0, offsetY: 2 }).clip(true)
        }.width('100%').alignItems(HorizontalAlign.Start)
        InfoDisclosure({ title: '校园数据说明', message: '实时服务使用已连接的校园数据。校园指南提供校方参考资料，每条资料可查看出处。' })
      }.width('100%').alignItems(HorizontalAlign.Start)
        .padding({ left: this.palette.pageInset, right: this.palette.pageInset, top: MobileRootLayout.topInset, bottom: 24 })
    }.width('100%').height('100%').linearGradient({ direction: GradientDirection.Bottom,
      colors: [[this.palette.rootWash, 0], [this.palette.canvas, MobileRootLayout.washEnd], [this.palette.canvas, 1]] })
      .scrollBar(BarState.Off).align(Alignment.TopStart)
  }
}
