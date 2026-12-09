import { AppTheme } from '../theme/AppTheme';
import { ThemePalette, themePalette } from '../theme/ThemePalette';

export interface SegmentOption {
  value: string;
  label: string;
}

// Single-choice segmented control: a raised thumb slides to the chosen segment.
// The thumb jumps without animation when the system asks for reduced motion.
@Component
export struct AppSegmented {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Prop options: SegmentOption[] = [];
  @Prop selected: string = '';
  @Prop compact: boolean = false;
  @Prop label: string = '';
  @State private trackWidth: number = 0;
  onSelect: (value: string) => void = () => {};

  private selectedIndex(): number {
    const index = this.options.findIndex((option: SegmentOption) => option.value === this.selected);
    return index < 0 ? 0 : index;
  }

  private segmentWidth(): number {
    return this.options.length > 0 ? Math.max(0, (this.trackWidth - 6) / this.options.length) : 0;
  }

  build() {
    Stack({ alignContent: Alignment.Start }) {
      if (this.trackWidth > 0 && this.options.length > 0) {
        Row().width(this.segmentWidth()).height('100%')
          .backgroundColor(this.palette.surface).borderRadius(this.palette.controlRadius - 3)
          .shadow({ radius: 6, color: this.palette.shadowSoft, offsetX: 0, offsetY: 1 })
          .translate({ x: this.selectedIndex() * this.segmentWidth() })
          .animation({ duration: AppTheme.motion(260), curve: Curve.FastOutSlowIn })
      }
      Row() {
        ForEach(this.options, (option: SegmentOption) => {
          Button({ type: ButtonType.Normal, stateEffect: false }) {
            Text(option.label).fontSize(this.palette.metaSize)
              .fontWeight(option.value === this.selected ? FontWeight.Medium : FontWeight.Regular)
              .fontColor(option.value === this.selected ? this.palette.ink : this.palette.secondary)
              .maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
          }.layoutWeight(1).height('100%').padding({ left: 4, right: 4 }).backgroundColor(Color.Transparent)
            .accessibilityText(`${this.label}${option.label}${option.value === this.selected ? '，已选中' : ''}`)
            .onClick(() => { if (option.value !== this.selected) { this.onSelect(option.value); } })
        }, (option: SegmentOption) => option.value)
      }.width('100%').height('100%')
    }.width('100%').height(this.compact ? 36 : 40).padding(3)
      .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
      .onAreaChange((_old: Area, area: Area) => { this.trackWidth = Number(area.width); })
  }
}
