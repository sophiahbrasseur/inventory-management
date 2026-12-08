---
name: saas-sidebar-redesign
description: Redesign a Vue 3 application's UI into a modern SaaS-style interface with a fixed vertical navigation sidebar on the left instead of a top nav bar, a consistent spacing scale, and a polished professional look. Use when asked to modernize, restyle, or restructure the layout or navigation of a Vue 3 app.
---

# SaaS Sidebar Redesign for Vue 3

Convert a top-nav Vue 3 app into a modern SaaS layout: left sidebar, slim top bar, consistent design tokens, polished components. This is a **visual and layout** change. Routes, data loading, API calls, i18n keys, and business logic must keep working exactly as before.

## Rules

1. **Do not change behaviour.** No changes to routes, API calls, props/events, or computed logic unless a layout need forces it (and say so).
2. **Reuse what exists.** Keep the existing `router-link` targets, i18n `t()` keys, composables, and component names. Add new keys to *every* locale file; never hardcode a visible string (and fix hardcoded nav labels you find).
3. **Tokens first, components second.** Put all colors, spacing, radii, shadows, and type sizes in CSS variables once, then reference them. No new magic numbers in component styles.
4. **Respect the project's design system and rules** in `CLAUDE.md` (palette, no emojis, custom SVG charts, etc.). If the project defines a palette, map it onto the tokens below instead of inventing a new one.
5. **Do the minimum structural change.** Restyle existing classes where possible instead of rewriting every view. If the project requires `.vue` edits to go through a specialist agent, follow that.

## Workflow

1. **Audit** (read-only): find the shell (`App.vue`), the router (`main.js` / `router/`), global styles, and the nav items. Note: where filters/toolbars sit, modals that depend on the layout, which views set their own `max-width`/padding, and any hardcoded colors/spacing repeated across views (`grep -rn "padding:\|margin:\|#[0-9a-f]\{6\}" src`).
2. **Define tokens** in the global stylesheet (or `App.vue` unscoped `<style>`).
3. **Rebuild the shell**: sidebar + main column (top bar + content).
4. **Normalize shared patterns**: page header, card, table, buttons, form controls, stat tiles, badges.
5. **Sweep views** for outliers (inline widths, odd paddings, off-palette colors) and align them to tokens.
6. **Verify** (see checklist). Report what changed and what you could not check.

## Design Tokens

Adapt the values to the project's palette. Defaults (slate neutrals, one accent):

```css
:root {
  /* Color */
  --color-bg: #f8fafc;          /* app background */
  --color-surface: #ffffff;     /* cards, sidebar */
  --color-border: #e2e8f0;
  --color-text: #0f172a;
  --color-text-muted: #64748b;
  --color-accent: #2563eb;
  --color-accent-soft: #eff6ff; /* active nav background */
  --color-success: #16a34a;
  --color-warning: #d97706;
  --color-danger: #dc2626;

  /* Spacing: 4px base. Use ONLY these. */
  --space-1: 4px;  --space-2: 8px;  --space-3: 12px; --space-4: 16px;
  --space-5: 24px; --space-6: 32px; --space-7: 48px;

  /* Shape and depth */
  --radius-sm: 6px; --radius-md: 8px; --radius-lg: 12px;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, .06);
  --shadow-md: 0 4px 12px rgba(15, 23, 42, .08);

  /* Type */
  --font-sans: -apple-system, "Segoe UI", Roboto, "Noto Sans JP", sans-serif;
  --text-xs: 12px; --text-sm: 14px; --text-md: 16px; --text-lg: 20px; --text-xl: 24px;

  /* Layout */
  --sidebar-width: 248px;
  --sidebar-width-collapsed: 72px;
  --topbar-height: 64px;
  --content-max: 1280px;
}
```

Spacing rules: gaps between sibling cards `--space-5`; card inner padding `--space-5`; form field gaps `--space-4`; icon-to-label `--space-3`. Never mix arbitrary values like 13px/18px/22px.

## Shell Layout

Replace the `<header class="top-nav">` shell with a CSS Grid shell. Keep `<router-view />` and modals as they are.

```vue
<template>
  <div class="app-shell" :class="{ 'sidebar-collapsed': collapsed }">
    <aside class="sidebar" aria-label="Primary">
      <div class="sidebar-brand">
        <h1>{{ t('nav.companyName') }}</h1>
        <span class="subtitle">{{ t('nav.subtitle') }}</span>
      </div>

      <nav class="sidebar-nav">
        <!-- one router-link per existing route; keep the same targets and t() keys -->
        <router-link v-for="item in navItems" :key="item.to" :to="item.to" class="nav-item">
          <span class="nav-label">{{ t(item.labelKey) }}</span>
        </router-link>
      </nav>

      <div class="sidebar-footer">
        <LanguageSwitcher />
      </div>
    </aside>

    <div class="shell-main">
      <header class="topbar">
        <button class="icon-btn sidebar-toggle" :aria-expanded="!collapsed"
                aria-label="Toggle navigation" @click="collapsed = !collapsed">
          <!-- inline SVG hamburger; no emoji, no icon library unless already installed -->
        </button>
        <div class="topbar-spacer" />
        <ProfileMenu @show-profile-details="..." @show-tasks="..." />
      </header>
      <FilterBar />            <!-- keep, if the app has one; restyle as a toolbar row -->
      <main class="main-content"><router-view /></main>
    </div>
  </div>
</template>
```

```css
.app-shell { display: grid; grid-template-columns: var(--sidebar-width) 1fr; min-height: 100vh; background: var(--color-bg); }
.app-shell.sidebar-collapsed { grid-template-columns: var(--sidebar-width-collapsed) 1fr; }
.sidebar { position: sticky; top: 0; height: 100vh; display: flex; flex-direction: column;
  background: var(--color-surface); border-right: 1px solid var(--color-border); padding: var(--space-4); overflow-y: auto; }
.shell-main { min-width: 0; display: flex; flex-direction: column; } /* min-width:0 stops wide tables from blowing out the grid */
.topbar { position: sticky; top: 0; z-index: 10; height: var(--topbar-height); display: flex; align-items: center;
  gap: var(--space-3); padding: 0 var(--space-5); background: var(--color-surface); border-bottom: 1px solid var(--color-border); }
.topbar-spacer { flex: 1; }
.main-content { width: 100%; max-width: var(--content-max); margin: 0 auto; padding: var(--space-5); }
```

Drive the nav from an array (`navItems = [{ to: '/', labelKey: 'nav.overview' }, ...]`) built from the existing links so adding a route is one line.

## Sidebar Details

- **Active state**: use `router-link`'s own `router-link-active` / `router-link-exact-active` classes. Use `exact` matching for `/`, otherwise Overview stays highlighted on every page. Style: `--color-accent-soft` background, `--color-accent` text, 600 weight, optional 3px left accent bar.
- **Item metrics**: height 40px, padding `0 var(--space-3)`, radius `--radius-md`, gap `--space-1` between items, hover background `--color-bg`.
- **Brand block** at top, utility controls (language, profile) at the bottom or in the top bar; don't leave them stranded.
- **Collapsed mode** (optional): hide `.nav-label` and `.subtitle`, center icons, show a `title` tooltip. Persist the choice in `localStorage`.
- **Icons**: only if the project already has an icon approach or the design system allows them. Prefer small inline SVGs (24px viewBox, `currentColor`, 20px rendered). Without icons, labels alone are fine; do not add emoji.
- **Long labels** (e.g. Japanese or German): allow `text-overflow: ellipsis` with `title`, don't let the sidebar grow.

## Responsive Behaviour

- `>= 1024px`: sidebar visible, optionally collapsible.
- `< 1024px`: sidebar becomes an off-canvas drawer (`position: fixed; transform: translateX(-100%)`, slides in when open) with a backdrop; the toggle button in the top bar opens it. Close on route change (`watch(() => route.path, ...)`) and on `Escape`.
- Grid becomes a single column: `grid-template-columns: 1fr`.
- Tables keep horizontal scroll inside their container (`overflow-x: auto`), never the page.

## Shared Component Patterns

Normalize these once in global CSS so every view inherits them:

- **Page header**: title `--text-xl`/600, subtitle `--text-sm` muted, `margin-bottom: var(--space-5)`.
- **Card**: surface background, 1px border, `--radius-lg`, `--shadow-sm`, padding `--space-5`. Card header with a bottom border or `--space-4` gap.
- **Stat tile**: label (xs, muted, uppercase optional) above value (xl, 600); status colors only as a small accent (left border or badge), not full-color fills.
- **Table**: sticky-looking header (`--color-bg` background, xs uppercase muted), row height ~48px, 1px row borders, hover row tint, numeric columns right-aligned with `font-variant-numeric: tabular-nums`.
- **Buttons**: primary (accent fill), secondary (border), ghost; one height (36-40px), `--radius-md`, visible `:focus-visible` ring (`outline: 2px solid var(--color-accent); outline-offset: 2px`), clear disabled state.
- **Inputs/selects/sliders**: same height and radius as buttons, accent color via `accent-color` for native range/checkbox.
- **Badges**: pill radius, soft background + darker text per status color.
- **Modals**: backdrop `rgba(15,23,42,.5)`, `--radius-lg`, `--shadow-md`, padding `--space-5`; keep existing open/close props and events.
- **Filter bar / toolbars**: a single row under the top bar with `--space-3` gaps, wrapping on narrow screens.

## Pitfalls

- **Scoped styles vs global tokens**: tokens live in an *unscoped* `<style>` (usually `App.vue`) so every component sees them.
- **Old top-nav CSS**: delete `.top-nav`, `.nav-container`, `.nav-tabs` rules once unused; stale `position: sticky; top: 0` on old headers will fight the new top bar.
- **Per-view widths and `100vw`**: remove view-level `max-width`/margins that assumed full-width and now double up with `.main-content`; avoid `100vw` (ignores the sidebar).
- **Sticky offsets**: any sticky element inside views (table headers, filter bars) must account for `--topbar-height`.
- **Full-height pages**: use `min-height: 100vh` on the shell, not `height`, so long pages scroll.
- **i18n**: new strings (toggle labels, aria-labels) go in all locale files; check that long translations still fit.
- **Charts**: custom SVG charts should keep `viewBox` and scale to container width, so verify they resize when the sidebar collapses.
- **Don't restyle by editing dozens of views** when a global rule would do; but do fix off-token values you find.

## Verification Checklist

Run these and report results honestly; say what you could not check.

- [ ] `npm run build` succeeds (delete any generated `dist/` that is not gitignored).
- [ ] Every route renders inside the new shell; active item highlights correctly (including `/` only on `/`).
- [ ] Nothing was lost from the old top bar (language switcher, profile menu, tasks/modals, filter bar).
- [ ] No horizontal page scrollbar at 1440px, 1024px, 768px, and 390px widths.
- [ ] Sidebar collapse/drawer works; keyboard: Tab reaches every nav item, focus ring is visible, `Escape` closes the drawer.
- [ ] Contrast of text and active states is readable (muted text on white stays at least 4.5:1).
- [ ] Spacing uses the scale: `grep -rnE "(padding|margin|gap):\s*[0-9]+px" src` shows only token-aligned values or a justified exception.
- [ ] If browser tooling is available (e.g. Playwright MCP), take screenshots at the widths above of at least the home page and a table-heavy page. If not, state that the visual check is unverified.

## Report Format

When finished, summarize: files changed, tokens introduced, nav items moved, behaviours intentionally unchanged, and the unchecked items from the checklist.
