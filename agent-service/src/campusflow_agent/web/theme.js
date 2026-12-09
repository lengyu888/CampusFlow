/* Appearance is device-local. Never rebuild app DOM or write account data to change it.
   The three palettes match the ArkUI-X client (theme/ThemePalette.ets). Before a choice is
   saved the page follows the system: dark uses night-ink, light uses ios-blue. */
(() => {
  const key = 'campusflow.themeId';
  const legacyKey = 'campusflow.theme';
  const themes = Object.freeze({
    'ios-blue': Object.freeze({ name: '清透蓝', note: '轻盈明亮，清晰聚焦' }),
    'paper-green': Object.freeze({ name: '纸页绿', note: '温和纸色，安静阅读' }),
    'night-ink': Object.freeze({ name: '夜幕黑', note: '深邃护眼，夜间专注' })
  });
  const valid = value => typeof value === 'string' && Object.hasOwn(themes, value);
  const media = typeof window.matchMedia === 'function' ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  const systemTheme = () => (media && media.matches ? 'night-ink' : 'ios-blue');

  let saved = null;
  let persisted = true;
  try {
    const stored = localStorage.getItem(key);
    if (valid(stored)) saved = stored;
    else {
      // Earlier Web builds stored ios-blue for the graphite dark look; paper-green kept its name.
      const legacy = localStorage.getItem(legacyKey);
      const migrated = legacy === 'ios-blue' ? 'night-ink' : legacy === 'paper-green' ? 'paper-green' : null;
      if (migrated) { saved = migrated; localStorage.setItem(key, migrated); }
    }
  } catch { persisted = false; }
  let current = saved || systemTheme();
  document.documentElement.dataset.theme = current;

  function refreshControls() {
    document.querySelectorAll('[data-theme-choice]').forEach(button => {
      const selected = button.dataset.themeChoice === current;
      button.setAttribute('aria-pressed', String(selected));
      button.classList.toggle('selected', selected);
    });
    const status = document.getElementById('themeStatus');
    if (!status) return;
    const { name, note } = themes[current];
    if (!persisted) status.textContent = `${name}已生效；此浏览器暂不允许保存偏好，关闭页面后可能需要重新选择。`;
    else if (!saved) status.textContent = `${name} · ${note}。当前跟随系统外观，选择后保存在此设备。`;
    else status.textContent = `${name} · ${note}。已保存在此设备。`;
  }

  function apply(value) {
    current = value;
    document.documentElement.dataset.theme = current;
    refreshControls();
  }

  function select(value, save = true) {
    if (!valid(value)) return false;
    if (save) {
      saved = value;
      try { localStorage.setItem(key, value); persisted = true; }
      catch { persisted = false; }
    }
    apply(value);
    return true;
  }

  function bind() {
    document.querySelectorAll('[data-theme-choice]').forEach(button => {
      button.addEventListener('click', () => select(button.dataset.themeChoice));
    });
    refreshControls();
  }
  if (media) {
    const follow = () => { if (!saved) apply(systemTheme()); };
    if (typeof media.addEventListener === 'function') media.addEventListener('change', follow);
    else if (typeof media.addListener === 'function') media.addListener(follow);
  }
  window.addEventListener('storage', event => {
    if (event.key !== key) return;
    saved = valid(event.newValue) ? event.newValue : null;
    apply(saved || systemTheme());
  });
  window.CampusFlowTheme = Object.freeze({ select, refreshControls, current: () => current, themes });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind, { once: true });
  else bind();
})();
