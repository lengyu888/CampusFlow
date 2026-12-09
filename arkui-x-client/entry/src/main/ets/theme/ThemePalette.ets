import { AppTheme } from './AppTheme';

export type AppThemeId = 'paper-green' | 'ios-blue' | 'night-ink';

// Flat immutable value objects: replacing the AppStorage value notifies every @StorageLink.
export interface ThemePalette {
  id: AppThemeId;
  name: string;
  canvas: string; surface: string; ink: string; secondary: string;
  accent: string; accentSoft: string; onAccent: string; line: string; outline: string;
  terracotta: string; success: string; successSoft: string; warning: string; warningSoft: string;
  danger: string; dangerSoft: string; dangerOutline: string; warningOutline: string;
  focus: string; pressed: string; pressedSoft: string; disabledContent: string; disabledSurface: string;
  rootWash: string; rootPrimary: string; courseInk: string; courseSoft: string; spotlightStart: string; spotlightEnd: string;
  bg: string; field: string; muted: string; quiet: string; blue: string; actionBlue: string;
  blueSoft: string; green: string; greenSoft: string; orange: string; orangeSoft: string;
  red: string; redSoft: string; separator: string;
  // Texture tokens: tinted shadows (two elevations), translucent bar surface, skeleton fill, hairline.
  shadowSoft: string; shadowRaised: string; barSurface: string; skeleton: string; hairline: string;
  pageInset: number; sectionGap: number; cardInset: number; cardRadius: number;
  controlRadius: number; pageTitle: number; sectionTitle: number; bodySize: number; metaSize: number;
}

export const THEME_PALETTE_KEY: string = 'campusflowThemePalette';
export const THEME_ID_KEY: string = 'campusflowThemeId';
export const DEFAULT_THEME_ID: AppThemeId = 'ios-blue';

export function themePalette(id: string): ThemePalette {
  if (id === 'night-ink') {
    return {
      id: 'night-ink', name: '夜幕黑',
      canvas: '#0E1117', surface: '#171C26',
      ink: '#F2F5FA', secondary: '#9BA5B7',
      accent: '#4DA3FF', accentSoft: '#192B44',
      onAccent: '#FFFFFF', line: '#273042',
      outline: '#6F7B91', terracotta: '#F09456',
      success: '#42C767', successSoft: '#173123',
      warning: '#F5A524', warningSoft: '#332714',
      danger: '#FF6B72', dangerSoft: '#381B20',
      dangerOutline: '#6B343D', warningOutline: '#664D25',
      focus: '#4DA3FF', pressed: '#2E7CF6', pressedSoft: '#213858',
      disabledContent: '#687387', disabledSurface: '#1E2431',
      rootWash: '#15223B', rootPrimary: '#2E7CF6',
      courseInk: '#ACA4FF', courseSoft: '#252347',
      spotlightStart: '#342D8C', spotlightEnd: '#5448C2',
      bg: '#0E1117', field: '#202736',
      muted: '#8B95A7', quiet: '#9BA5B7',
      blue: '#4DA3FF', actionBlue: '#4DA3FF', blueSoft: '#192B44',
      green: '#42C767', greenSoft: '#173123',
      orange: '#F5A524', orangeSoft: '#332714',
      red: '#FF6B72', redSoft: '#381B20',
      separator: '#273042',
      shadowSoft: '#59000000', shadowRaised: '#8C000000', barSurface: '#F01A202B',
      skeleton: '#232A38', hairline: '#1FFFFFFF',
      pageInset: AppTheme.pageInset, sectionGap: AppTheme.sectionGap, cardInset: AppTheme.cardInset,
      cardRadius: AppTheme.cardRadius, controlRadius: AppTheme.controlRadius,
      pageTitle: AppTheme.pageTitle, sectionTitle: AppTheme.sectionTitle,
      bodySize: AppTheme.bodySize, metaSize: AppTheme.metaSize
    };
  }
  const blue = id === 'ios-blue';
  return {
    id: blue ? 'ios-blue' : 'paper-green', name: blue ? '清透蓝' : '纸页绿',
    canvas: blue ? '#F2F2F7' : AppTheme.canvas, surface: blue ? '#FFFFFF' : AppTheme.surface,
    ink: blue ? '#1C1C1E' : AppTheme.ink, secondary: blue ? '#565865' : AppTheme.secondary,
    accent: blue ? '#007AFF' : AppTheme.accent, accentSoft: blue ? '#EAF3FF' : AppTheme.accentSoft,
    onAccent: blue ? '#FFFFFF' : AppTheme.onAccent, line: blue ? '#E5E5EA' : AppTheme.line,
    outline: blue ? '#8E8E93' : AppTheme.outline, terracotta: blue ? '#C05600' : AppTheme.terracotta,
    success: blue ? '#248A3D' : AppTheme.success, successSoft: blue ? '#EAF7EE' : AppTheme.successSoft,
    warning: blue ? '#C05600' : AppTheme.warning, warningSoft: blue ? '#FFF4E5' : AppTheme.warningSoft,
    danger: blue ? '#D70015' : AppTheme.danger, dangerSoft: blue ? '#FFF0F1' : AppTheme.dangerSoft,
    dangerOutline: blue ? '#E8ACB3' : AppTheme.dangerOutline,
    warningOutline: blue ? '#E3BF96' : AppTheme.warningOutline,
    focus: blue ? '#007AFF' : AppTheme.focus, pressed: blue ? '#005FCC' : AppTheme.pressed,
    pressedSoft: blue ? '#D4E7FF' : AppTheme.pressedSoft,
    disabledContent: blue ? '#74747E' : AppTheme.disabledContent,
    disabledSurface: blue ? '#E5E5EA' : AppTheme.disabledSurface,
    rootWash: blue ? '#DCE9FC' : '#E4ECDD', rootPrimary: blue ? '#0867CB' : AppTheme.accent,
    courseInk: blue ? '#4C47AD' : '#8A4B32', courseSoft: blue ? '#ECE9FA' : '#F2E7DF',
    spotlightStart: blue ? '#3F35A6' : '#84432C', spotlightEnd: blue ? '#5D52CB' : '#A46147',
    bg: blue ? '#F2F2F7' : AppTheme.bg, field: blue ? '#F2F2F7' : AppTheme.field,
    muted: blue ? '#63636E' : AppTheme.muted, quiet: blue ? '#565865' : AppTheme.quiet,
    blue: blue ? '#007AFF' : AppTheme.blue, actionBlue: blue ? '#007AFF' : AppTheme.actionBlue,
    blueSoft: blue ? '#EAF3FF' : AppTheme.blueSoft,
    green: blue ? '#248A3D' : AppTheme.green, greenSoft: blue ? '#EAF7EE' : AppTheme.greenSoft,
    orange: blue ? '#C05600' : AppTheme.orange, orangeSoft: blue ? '#FFF4E5' : AppTheme.orangeSoft,
    red: blue ? '#D70015' : AppTheme.red, redSoft: blue ? '#FFF0F1' : AppTheme.redSoft,
    separator: blue ? '#E5E5EA' : AppTheme.separator,
    shadowSoft: blue ? '#0D1C1C1E' : '#0E29352F', shadowRaised: blue ? '#1F1C1C1E' : '#1F29352F',
    barSurface: blue ? '#F2FFFFFF' : '#F2FFFEFB', skeleton: blue ? '#E8E8ED' : '#ECE9E1',
    hairline: blue ? '#14000000' : '#1429352F',
    pageInset: AppTheme.pageInset, sectionGap: AppTheme.sectionGap, cardInset: AppTheme.cardInset,
    cardRadius: AppTheme.cardRadius, controlRadius: AppTheme.controlRadius,
    pageTitle: AppTheme.pageTitle, sectionTitle: AppTheme.sectionTitle,
    bodySize: AppTheme.bodySize, metaSize: AppTheme.metaSize
  };
}

export function validThemeId(value: string | undefined): AppThemeId {
  return value === 'ios-blue' || value === 'paper-green' || value === 'night-ink' ? value : DEFAULT_THEME_ID;
}

let initialized: boolean = false;

export function initializeAppTheme(): void {
  if (initialized) { return; }
  // Persist only the small preference, never account/form/navigation state or the palette object.
  PersistentStorage.persistProp(THEME_ID_KEY, DEFAULT_THEME_ID);
  const id = validThemeId(AppStorage.get<string>(THEME_ID_KEY));
  AppStorage.setOrCreate<string>(THEME_ID_KEY, id);
  AppStorage.setOrCreate<ThemePalette>(THEME_PALETTE_KEY, themePalette(id));
  initialized = true;
}

export function selectAppTheme(value: AppThemeId): void {
  initializeAppTheme();
  const id = validThemeId(value);
  if (AppStorage.get<string>(THEME_ID_KEY) === id) { return; }
  AppStorage.setOrCreate<string>(THEME_ID_KEY, id);
  // A fresh object reference is essential; a static getter alone is not observable UI state.
  AppStorage.setOrCreate<ThemePalette>(THEME_PALETTE_KEY, themePalette(id));
}
