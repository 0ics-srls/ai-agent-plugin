# Package UI

Read this when you add or change the `ui` section of `dataplatform.json` or anything under `ui/`, or when a registration fails with `UiFileMissing`, `UiTooLarge`, `UiRequiresAdmin`, `UiStorageRejected`, `PermissionToolMissing`.
Examples use package `example` (repo `dp-example`), so every custom element starts with `dp-example-`.

## The model

- The UI is optional. Without it the Console shows one generic Screen per operator Tool (a form from `parameters`, a result table).
- You ship prebuilt custom elements (plain JS, or Angular Elements) in `ui/dist/`, committed to git at the registered tag. The Host never runs `npm` or a build.
- The Console loads `ui/dist/main.js` with `import()` and mounts your elements inside its own page (same origin, no iframe, no Shadow DOM).
- Your elements get one input, `context`, and reach data only through `context.tools.call`.
- Registering or confirming an upgrade of a package with a `ui` section needs the `admin` role.

## Two ways to build a Screen

| Way | When | How |
|---|---|---|
| Plain custom element (no build) | One to three simple Screens: a list, a form, an action. You have no SDK tarball. | Hand-write `ui/dist/main.js`: a class extending `HTMLElement` with a `context` setter, `customElements.define('dp-<name>-<screen>', ...)`. The package template ships one (`ui/dist/main.js`, `ui/dist/styles.css`). |
| Angular + the SDK | Many Screens, routing, PrimeNG widgets. | Sections "Get the SDK" to "Minimal source" below. |

Plain element rules: render with `document.createElement` and `textContent` (never `innerHTML` with data); no `style="..."` attributes and no `<style>` elements (CSP), put CSS in a file listed in `ui.styles`, scoped under your tag; the Console sets a NEW `context` object on every URL, locale or theme change, so the setter must cope with being called again.

Try a plain element before registering: a page next to `ui/dist/` (keep it out of `ui/dist/`, e.g. `ui/preview.html`)
that imports `./dist/main.js`, creates the element and sets a stub `context`, served with `python -m http.server`
from `ui/`:

```html
<!doctype html><link rel="stylesheet" href="dist/styles.css"><script type="module">
import './dist/main.js';
const el = document.createElement('dp-example-records');
el.context = { locale: 'en', theme: 'light', user: { name: 'me', roles: ['admin'] }, setTitle: t => document.title = t,
  notify: (level, m) => console.log(level, m), confirm: async () => true, navigate() {}, navigateScreen() {}, refreshBadges() {},
  tools: { call: async (tool, input) => ({ data: [{ id: '1', data: { name: 'a' }, note: null, updated_at: new Date().toISOString() }], truncated: false, next: null }) } };
document.body.append(el);
</script>
```

## Extension points

| Manifest key | Element name | Where it shows |
|---|---|---|
| `ui.screens[]` | `dp-<package>-<id>` | A page in the package submenu, route `/p/<package>/<screen>/<subPath>` |
| `ui.widgets[]` | `dp-<package>-w-<id>` | A card on the Console dashboard (`size`: `s`, `m`, `l`) |
| `ui.sourceTabs[]` | `dp-<package>-t-<id>` | A tab on the Source detail page for the listed Source types |

The `screens[].element` pattern is `^dp-[a-z0-9-]+$`; use exactly the prefix `dp-<package>-`. Widget and tab patterns require `-w-` and `-t-`.

## The `ui` section

```json
"ui": {
  "hostUiApi": "1",
  "entry": "ui/dist/main.js",
  "styles": ["ui/dist/styles.css"],
  "menu": { "label": { "sk": "Priklad", "en": "Example", "it": "Esempio" }, "icon": "pi pi-list", "order": 900 },
  "screens": [
    { "id": "items", "element": "dp-example-items", "label": { "sk": "Polozky", "en": "Items" }, "icon": "pi pi-list", "default": true,
      "badge": { "tool": "items_pending_count" }, "roles": ["operator"] }
  ],
  "permissions": ["tools:items_*", "navigate"]
}
```

| Key | Rule |
|---|---|
| `hostUiApi` | `"1"` |
| `entry` | `^ui/.+\.js$`, must exist. Importing it defines every element. |
| `styles` | Optional list of `^ui/.+\.css$`, must exist. Injected once into `<head>`. Leave it out if you have no CSS. |
| `menu.label`, `screens[].label` | Object with `sk` and `en` (required) and `it` (optional). |
| `icon` | PrimeIcons class, `^pi pi-[a-z0-9-]+$`. |
| `screens[].id` | `^[a-z][a-z0-9-]*$`, unique; it is the URL segment. At most one `default: true`. |
| `screens[].badge.tool` | An operator Tool that returns `{ "count": n }` or one row with a `count` column. Shown next to the menu entry. |
| `screens[].roles` | Only Operators with one of these roles see the Screen. Screens only. |
| `sourceTabs[].sourceTypes` | Keys of your `sourceTypes`. The element gets `context.source = { id, sourceType }`. |
| `permissions` | `navigate` and `tools:<name or glob>`. Each `tools:` entry must match at least one Tool (`PermissionToolMissing`). Not enforced at run time yet; list what you call. |

## `ui/` layout

```
ui/
├── package.json, package-lock.json, angular.json, tsconfig*.json
├── vendor/olx-package-ui-sdk-<version>.tgz   the SDK tarball (see "Get the SDK")
├── src/main.ts                               defines the elements
├── src/app/...                               components, tests
└── dist/                                     BUILD OUTPUT, committed
    ├── main.js                               single ES module bundle
    ├── styles.css                            optional
    └── 3rdpartylicenses.txt                  written by the build
```

- The whole `ui/dist/` folder is copied at registration, with a SHA-256 per file, and served at `/package-ui/<package>/<version>/`.
- Size limit: the sum of all files in `ui/dist/` must be at most `PackageUi:MaxBytes` (Host setting, default 5 MiB = 5242880 bytes). Over it: `UiTooLarge`. Typical bundle: 1.4 MB.
- No symbolic links in `dist/` (`UiStorageRejected`).
- Do not put an `index.html` in `dist/` and do not load `zone.js`.
- Rebuild and commit `dist/` in the same commit as the source change. A stale `dist/` is what gets registered.
- A version's UI is stored once. Fix a UI bug with a new package version.

## Get the SDK

The SDK npm package is `@olx/package-ui-sdk` (Angular 21, entry points `@olx/package-ui-sdk`, `@olx/package-ui-sdk/contract`, `@olx/package-ui-sdk/testing`).

- It is NOT on the public npm registry today. Ask the platform maintainers for the tarball `olx-package-ui-sdk-<version>.tgz` (current: 0.3.0).
- Put it in `ui/vendor/` and commit it. Reference it with `file:`, so `npm ci` works offline and the build is reproducible.

## Build setup

`ui/package.json`:

```json
{
  "name": "dp-example-ui",
  "version": "0.0.0",
  "private": true,
  "scripts": { "build": "ng build", "test": "ng test --watch=false" },
  "dependencies": {
    "@angular/common": "^21.2.0",
    "@angular/compiler": "^21.2.0",
    "@angular/core": "^21.2.0",
    "@angular/elements": "^21.2.0",
    "@angular/forms": "^21.2.0",
    "@angular/platform-browser": "^21.2.0",
    "@angular/router": "^21.2.0",
    "@olx/package-ui-sdk": "file:vendor/olx-package-ui-sdk-0.3.0.tgz",
    "@primeng/themes": "^21.0.4",
    "primeng": "^21.1.9",
    "rxjs": "~7.8.0",
    "tslib": "^2.3.0"
  },
  "devDependencies": {
    "@angular/build": "^21.2.15",
    "@angular/cli": "^21.2.15",
    "@angular/compiler-cli": "^21.2.0",
    "jsdom": "^28.0.0",
    "typescript": "~5.9.2",
    "vitest": "^4.0.8"
  }
}
```

`ui/angular.json` (the parts that matter):

```json
{
  "version": 1,
  "projects": {
    "dp-example-ui": {
      "projectType": "application",
      "root": "",
      "sourceRoot": "src",
      "architect": {
        "build": {
          "builder": "@angular/build:application",
          "options": {
            "browser": "src/main.ts",
            "tsConfig": "tsconfig.app.json",
            "index": false,
            "polyfills": [],
            "outputPath": { "base": "dist", "browser": "" },
            "outputHashing": "none",
            "sourceMap": false
          },
          "configurations": {
            "production": {
              "optimization": true,
              "budgets": [{ "type": "initial", "maximumWarning": "1.5MB", "maximumError": "2MB" }]
            }
          },
          "defaultConfiguration": "production"
        },
        "test": { "builder": "@angular/build:unit-test", "options": { "tsConfig": "tsconfig.spec.json" } }
      }
    }
  }
}
```

| Option | Why |
|---|---|
| `index: false` | No HTML; the Console imports `main.js`. |
| `polyfills: []` | No `zone.js`; elements run zoneless. |
| `outputHashing: none` | The file must be called `main.js`; the version in the URL makes it immutable. |
| `outputPath` `{ base: dist, browser: "" }` | Files land directly in `ui/dist/`. |

Build: `cd ui && npm ci && npm run build`, then commit `ui/dist/`.

## Minimal source

`ui/src/main.ts`:

```ts
import { provideZonelessChangeDetection } from '@angular/core';
import { definePackageScreens, providePackagePrimeNG } from '@olx/package-ui-sdk';
import { ItemsScreen } from './app/items.screen';

// Keys are the element tags; they must start with dp-<package>-.
await definePackageScreens(
  'example',
  { 'dp-example-items': ItemsScreen },
  { providers: [providePackagePrimeNG({ packageName: 'example' }), provideZonelessChangeDetection()] },
);
```

`ui/src/app/items.screen.ts`:

```ts
import { ChangeDetectionStrategy, Component, forwardRef, input, signal, type OnInit } from '@angular/core';
import { connectPackageScreen, providePackageContext, type PackageScreenContext } from '@olx/package-ui-sdk';

interface Item { id: string; title: string }
interface Envelope<T> { data: T[]; truncated: boolean; next: string | null }

@Component({
  selector: 'dp-example-items-root',
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [providePackageContext(forwardRef(() => ItemsScreen))],
  template: `
    @for (item of items(); track item.id) { <div class="dp-example-row">{{ item.title }}</div> }
    @if (error()) { <p>{{ error() }}</p> }
  `,
})
export class ItemsScreen implements OnInit {
  /** Set by the Console; a NEW object on every change. */
  readonly context = input.required<PackageScreenContext>();
  readonly items = signal<Item[]>([]);
  readonly error = signal<string | null>(null);

  constructor() {
    connectPackageScreen(this.context);
  }

  ngOnInit(): void {
    // The input is set before ngOnInit; never read context() in the constructor.
    void this.load();
  }

  private async load(): Promise<void> {
    try {
      const answer = await this.context().tools.call<Envelope<Item>>('items_list', { take: 50, skip: 0 });
      this.items.set(answer.data);
    } catch (e) {
      this.error.set(e instanceof Error ? e.message : String(e));
    }
  }
}
```

- Every root component (Screen, widget, tab) declares `context = input.required<PackageScreenContext>()`, lists `providePackageContext(forwardRef(() => Self))` and calls `connectPackageScreen(this.context)` in its constructor.
- Child components read the context with `injectPackageContext()` (a signal).
- `definePackageScreens` may run once per page; guard against a second load by checking `customElements.get(tag)` first.

## What `context` gives

| Member | Use |
|---|---|
| `package.name`, `package.version`, `screen`, `subPath`, `query` | Where you are. Render from `subPath` and `query`. |
| `locale` (`sk`, `en`, `it`), `theme` (`light`, `dark`) | Translate and theme. Your package owns its translations. |
| `user.name`, `user.roles` | Show or hide actions. The Gateway still checks roles. |
| `source` | Only in Source tabs: `{ id, sourceType }`. |
| `tools.call<T>(tool, input?)` | Calls a Tool of THIS package with the Operator's token. Resolves to the envelope `{ data, truncated, next, ... }`; read `.data`. Rejects on errors. |
| `navigate(subPath, query?)` | Move inside the current Screen. |
| `navigateScreen(screen, subPath?)` | Open another Screen of the package. |
| `setTitle(title)` | Breadcrumb and tab title. |
| `notify(level, message)` | Console toast: `success`, `info`, `warn`, `error`. |
| `confirm(message)` | Console dialog; resolves to `true`/`false`. |
| `refreshBadges()` | Re-read menu badges, e.g. after a write. |
| `assets.url(path)` | `blob:` URL of a file under the package data root. See below. |
| `objects.publicUrl(key)` | Public URL of an object key, or `null`. See below. |
| `cspNonce` | Used by the SDK; you do not touch it. |

`tools.call` notes:

- Operator Tools run as the write role and are audited. Public Tools run read-only.
- The input object is the Tool's arguments (snake_case keys as in `parameters`).
- Page with your own `take`/`skip` parameters; do not rely on `cursor` from a Screen.
- Call `refreshBadges()` after a write that changes a badge count.

## Assets and public objects

| | `context.assets.url(path)` | `context.objects.publicUrl(key)` |
|---|---|---|
| What | A file in the package data root on the Host disk (`<dataRoot>/dp-<package>/...`), written by your pipeline steps | An object your pipeline uploaded with public read to the Host's object storage |
| Returns | `Promise<string>`, a `blob:` URL (fetched with the Operator's token) | `string` URL, or `null` when the Host has no public storage |
| Path rule | Relative, no `..`, no backslash, no leading `/` or drive, at most 512 characters | Bucket-relative key, no empty, `.` or `..` segment, no `?` or `#`, at most 1024 characters |
| File types | `.png`, `.jpg`, `.jpeg`, `.webp`, `.pdf` | Any, as served by the storage |
| Use for | Operator-only previews; files that may be deleted after a clean Run | Images that must last and load fast |

- A Tool returns the path or key; the Screen turns it into a URL. Never build Host URLs yourself.
- Handle `null` from `publicUrl` (fall back to `assets` or a placeholder).
- Both are additive members: an older Host throws `AssetsUnavailableError` / `ObjectsUnavailableError` from `injectPackageAssets()` / `injectPackageObjects()`.

## Rules for elements

| Rule | Reason |
|---|---|
| Data only through `context.tools.call`. No `fetch` to Host, Gateway or other URLs. | The Console CSP allows `connect-src` only to the Host itself; direct calls fail and leak tokens. |
| No `zone.js`, no global polyfills; use `provideZonelessChangeDetection()`. | Several Angular runtimes share the page. |
| No Router bound to `window.location`. Use `providePackageRouter(routes)` only in the current Screen; widgets and tabs never route. | One Router per package; the Console owns the URL. |
| No Shadow DOM. Scope all CSS under your element tags. Do not style `html`, `body` or other tags. | PrimeNG overlays attach to `body`; isolation is by tag prefix. |
| No inline `<style>` elements and no scripts from other origins. | CSP: `script-src 'self'`; `<style>` elements need the nonce (the SDK sets it for Angular and PrimeNG). |
| `customElements.define` only for tags with your prefix (let the SDK do it). | Tags are global per browser tab. |
| Use PrimeNG through `providePackagePrimeNG({ packageName })` and the Console CSS variables (`--p-*`). | Dark mode and the Console look work automatically. |
| Images only from `self`, `data:`, `blob:` and the Host's public object origin. | CSP `img-src`. |

The Console CSP is set by the Host (`PackageUi:Csp`); a package cannot widen it.

## Operator Screen outline (list + action)

1. Tools: `items_list` (operator or public, `take`/`skip`, returns rows), `items_pending_count` (operator, returns one row with `count`), `item_rename` (operator, returns `affected_rows`).
2. Manifest: one Screen `items` with `badge.tool: items_pending_count`, `permissions: ["tools:items_*", "tools:item_rename", "navigate"]`.
3. Root component: reads `subPath`; empty = list, otherwise the detail of id `subPath`.
4. List: `tools.call('items_list', { take, skip })`, a PrimeNG table, row click `context.navigate(row.id)`.
5. Detail: form; on save `await context.confirm(...)`, `tools.call('item_rename', { id, title })`; if `affected_rows` is 0 `notify('warn', ...)`, else `notify('success', ...)`, `refreshBadges()`, `navigate('')`.
6. Texts in `sk`, `en`, `it` from your own dictionaries chosen by `context.locale`.

## Test the UI

- Unit tests: `ng test` with Vitest. Build a context with `createPackageContext({ tools: createStubTools({ items_list: () => ({ data: [...], truncated: false, next: null }) }) })` from `@olx/package-ui-sdk/testing`; `createStubAssets()` and `createStubObjects()` are included.
- In the Console: register the package on a development Host. In dev mode the Console can load a local build instead: set `localStorage['packageUi.override.<package>'] = '<your ng serve URL>/main.js'` (works only when the Host lists your dev origin in its CSP).
- Check `dist/`: `main.js` exists, no `index.html`, no `zone.js` inside, total size under the limit.
