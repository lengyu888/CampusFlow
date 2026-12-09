import { AppIcon } from './AppIcon';
import { AppTheme } from '../theme/AppTheme';
import { ThemePalette, themePalette } from '../theme/ThemePalette';

// Unknown means the result needs checking; it must never look like confirmed success.
// Only a success notice may fade on its own; errors stay until the user acts on them.
export function feedbackAutoHides(kind: string, autoHideMs: number): boolean {
  return kind === 'success' && autoHideMs > 0;
}

@Component
export struct FeedbackPanel {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('restartTimer') @Prop kind: string = 'info';
  @Watch('restartTimer') @Prop title: string = '';
  @Watch('restartTimer') @Prop message: string = '';
  @Prop autoHideMs: number = 0;
  @State private dismissed: boolean = false;
  private timer: number = -1;
  @Prop actionLabel: string = '';
  @Prop busy: boolean = false;
  onAction: () => void = () => {};
  // Called once the fade has finished so the owner can drop the message and its spacing.
  onHidden: () => void = () => {};

  aboutToAppear(): void { this.restartTimer(); }
  aboutToDisappear(): void { this.clearTimer(); }

  private clearTimer(): void {
    if (this.timer !== -1) { clearTimeout(this.timer); this.timer = -1; }
  }

  private restartTimer(): void {
    this.clearTimer();
    this.dismissed = false;
    if (!feedbackAutoHides(this.kind, this.autoHideMs)) { return; }
    this.timer = setTimeout(() => {
      this.timer = -1;
      animateTo({ duration: AppTheme.motion(240), curve: Curve.EaseOut, onFinish: () => this.onHidden() },
        () => { this.dismissed = true; });
    }, this.autoHideMs);
  }

  private color(): string {
    if (this.kind === 'error') { return this.palette.danger; }
    if (this.kind === 'success') { return this.palette.success; }
    if (this.kind === 'warning' || this.kind === 'unknown') { return this.palette.warning; }
    return this.palette.secondary;
  }

  private panelBackground(): string {
    if (this.kind === 'error') { return this.palette.dangerSoft; }
    if (this.kind === 'success') { return this.palette.successSoft; }
    if (this.kind === 'warning' || this.kind === 'unknown') { return this.palette.warningSoft; }
    return this.palette.surface;
  }

  private panelBorderColor(): string {
    if (this.kind === 'error') { return this.palette.dangerOutline; }
    if (this.kind === 'warning' || this.kind === 'unknown') { return this.palette.warningOutline; }
    return this.palette.line;
  }

  private icon(): string {
    if (this.kind === 'success') { return 'check'; }
    if (this.kind === 'error' || this.kind === 'warning' || this.kind === 'unknown') { return 'warning'; }
    return 'info';
  }

  build() {
    Column() {
      if (!this.dismissed) { this.Panel() }
    }.width('100%')
  }

  @Builder
  private Panel() {
    Column({ space: 8 }) {
      Row({ space: 10 }) {
        if (this.kind === 'loading') {
          LoadingProgress().width(20).height(20).color(this.palette.accent)
        } else {
          AppIcon({ name: this.icon(), iconSize: 20, color: this.color() })
        }
        Text(this.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
          .fontColor(this.palette.ink).layoutWeight(1).wordBreak(WordBreak.BREAK_WORD)
      }.width('100%').alignItems(VerticalAlign.Top)
      if (this.message.length > 0) {
        Text(this.message).fontSize(this.palette.metaSize).lineHeight(21).fontColor(this.palette.secondary)
          .width('100%').wordBreak(WordBreak.BREAK_WORD).padding({ left: 30 })
      }
      if (this.actionLabel.length > 0) {
        Button({ type: ButtonType.Normal }) {
          Text(this.busy ? '处理中…' : this.actionLabel).fontSize(this.palette.bodySize)
            .fontColor(this.busy ? this.palette.disabledContent : (this.kind === 'error' ? this.palette.danger : this.palette.accent))
            .width('100%').textAlign(TextAlign.Center).wordBreak(WordBreak.BREAK_WORD)
        }.width('100%').constraintSize({ minHeight: 44 }).padding({ left: 12, right: 12, top: 8, bottom: 8 })
          .backgroundColor(this.busy ? this.palette.disabledSurface :
            (this.kind === 'error' || this.kind === 'warning' || this.kind === 'unknown' ? this.palette.surface : this.palette.accentSoft))
          .borderRadius(this.palette.controlRadius).enabled(!this.busy).onClick(() => this.onAction())
      }
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset)
      .backgroundColor(this.panelBackground()).borderRadius(this.palette.cardRadius)
      .border({ width: 1, color: this.panelBorderColor() })
      .transition(TransitionEffect.OPACITY.combine(TransitionEffect.translate({ y: -6 }))
        .animation({ duration: AppTheme.motion(220), curve: Curve.FastOutSlowIn }))
  }
}
