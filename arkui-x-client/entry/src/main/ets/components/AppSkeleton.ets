import { AppTheme } from '../theme/AppTheme';
import { ThemePalette, themePalette } from '../theme/ThemePalette';

export function skeletonRows(count: number): number[] {
  const rows: number[] = [];
  for (let index = 0; index < Math.max(0, Math.min(8, count)); index++) { rows.push(index); }
  return rows;
}

// Placeholder shaped like the content that is loading, with a slow breathing pulse.
// The pulse is skipped entirely under reduced motion.
@Component
export struct AppSkeleton {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Prop rows: number = 3;
  @Prop hero: boolean = false;
  @Prop label: string = '正在加载';
  @State private dimmed: boolean = false;
  private timer: number = -1;

  aboutToAppear(): void {
    if (AppTheme.motion(1) > 0) { this.timer = setTimeout(() => { this.dimmed = true; }, 16); }
  }

  aboutToDisappear(): void {
    if (this.timer !== -1) { clearTimeout(this.timer); this.timer = -1; }
  }

  @Builder
  private Bar(width: string, height: number) {
    Row().width(width).height(height).backgroundColor(this.palette.skeleton).borderRadius(height / 2)
  }

  build() {
    Column({ space: 12 }) {
      if (this.hero) {
        Column({ space: 12 }) {
          this.Bar('28%', 12)
          this.Bar('62%', 18)
          this.Bar('38%', 48)
        }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset + 4)
          .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
          .border({ width: 0.5, color: this.palette.line })
      }
      if (this.rows > 0) {
        Column() {
          ForEach(skeletonRows(this.rows), (row: number) => {
            Row({ space: 12 }) {
              Row().width(36).height(36).backgroundColor(this.palette.skeleton).borderRadius(11)
              Column({ space: 8 }) {
                this.Bar(row % 2 === 0 ? '58%' : '46%', 13)
                this.Bar(row % 2 === 0 ? '34%' : '40%', 11)
              }.layoutWeight(1).alignItems(HorizontalAlign.Start)
            }.width('100%').padding({ left: 16, right: 16, top: 14, bottom: 14 })
          }, (row: number) => `${row}`)
        }.width('100%').backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
          .border({ width: 0.5, color: this.palette.line })
      }
    }.width('100%')
      .opacity(this.dimmed ? 0.5 : 1)
      .animation({ duration: AppTheme.motion(900), curve: Curve.EaseInOut, iterations: -1, playMode: PlayMode.Alternate })
      .accessibilityGroup(true).accessibilityText(this.label)
  }
}
