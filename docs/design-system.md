# PROHORI.AI Design System

**Tagline:** *Observe. Reason. Protect.*

## 1. Visual Brand Identity

- **Logo Mark (`frontend/src/components/brand/ProhoriLogo.tsx`, `frontend/public/favicon.svg`)**: Original inline SVG combining a geometric protective shield perimeter with a live observation waveform pulse in brand teal (`--brand`).
- **Variants**: `wordmark`, `symbol` (collapsed rail / icon), `sidebar` (adaptive compact layout). Works cleanly on both Dark and Light surfaces using CSS custom properties.

## 2. Semantic Color Tokens (`frontend/src/styles.css`)

| Token | Dark (`:root.dark`) | Light (`:root.light`) | Semantic Meaning |
|---|---|---|---|
| `--bg-canvas` | `#0b1018` | `#f5f7fb` | Primary viewport backdrop |
| `--bg-surface` | `#101722` | `#ffffff` | Card, sidebar, header, drawer surface |
| `--bg-elevated` | `#131c29` | `#f8fafc` | Nested table headers, cards, diff headers |
| `--bg-surface-2` | `#182231` | `#edf2f7` | Secondary controls, badges |
| `--border-subtle` | `#243041` | `#dbe3ee` | 1px hairline separation |
| `--text-primary` | `#e7edf5` | `#0f172a` | Headings, values, active text |
| `--text-secondary` | `#94a3b8` | `#475569` | Labels, metadata, subtitles |
| `--text-muted` | `#64748b` | `#64748b` | Timestamps, secondary indices |
| `--brand` | `#2dd4bf` | `#0d9488` | Primary brand actions, active navigation accent |
| `--success` | `#22c55e` | `#16a34a` | Healthy, PASS, RESOLVED, Authorized |
| `--warning` | `#f59e0b` | `#d97706` | SEV-2, Needs Review, Waiting, Partial |
| `--danger` | `#ef4444` | `#dc2626` | SEV-1, Blocked, Escalated, Failed |
| `--info` | `#60a5fa` | `#2563eb` | SEV-3, Running, Detecting, Attributing |

## 3. Typography & Bundled Local Fonts

Fonts are bundled directly via Fontsource (zero runtime CDN fetches):

- **UI Sans**: `"Inter Variable", Inter, ui-sans-serif, system-ui, sans-serif` (`@fontsource-variable/inter`)
- **Tabular Monospace**: `"JetBrains Mono Variable", "JetBrains Mono", ui-monospace, monospace` (`@fontsource-variable/jetbrains-mono`) used for trace/incident/saga IDs, revisions, timestamps (BST), field paths, and numeric metrics.

## 4. Standardized Component Primitives (`frontend/src/components/ui/`)

- **`StatusPill.tsx` + `statusTone.ts`**: Non-ambiguous semantic color + dot separation (`SEV-1` = red/danger, `SEV-2` = amber/warning, `SEV-3` = blue/info, `RESOLVED`/`PASS` = green/success, `Pending` = neutral).
- **`ConfigDiffViewer.tsx`**: Git-inspired unified & side-by-side field diff viewer with explicit provenance tags (`Historical Change`, `Proposed Remediation`, `Authorized Remediation`, `Applied Configuration`). Never fabricates complete YAML when only field-level changes exist.
- **`Drawer.tsx`**: Accessible `role="dialog" aria-modal="true"` slide-over panel with `Escape` key closing.
- **`CommandPalette.tsx`**: `Ctrl+K` / `Cmd+K` bounded entity & route search with direct 32-hex distributed trace jump.
- **`States.tsx` & `Toast.tsx`**: Uniform `PageHeader`, `MetricCard`, `SkeletonBlock`, `EmptyState`, `ErrorState` (explicit HTTP `409`, `503`, `401/403`, and network recovery guidance), `StaleBanner`, `ProvenanceBadge`, and accessible `ToastProvider`.

## 5. Accessibility & Motion

- Focus-visible rings (`2px solid var(--brand)`), semantic `<header>` / `<nav>` / `<main>` / `<footer>` landmarks, keyboard navigation in Command Palette and Drawers, non-color status indicators, text equivalents under Recharts visualizations, and `@media (prefers-reduced-motion: reduce)` overrides.
