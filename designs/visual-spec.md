# Solidus

Use a charcoal canvas, clear white type and the existing two-stroke violet mark. A company has one place for its figures and its written work. A persistent index on a wide screen becomes the current subject's button on a narrow screen. Figures lead, plots show change and tables give the evidence. Keep actions next to their object and put infrequent choices behind one clearly named control.

## Rules for every screen

- One page title, one current subject and one set of period controls. Show the real fiscal basis. Never manufacture a missing comparison, level, estimate, score, summary or finding. Present the service's order and precision. Formatting amounts and mapping observations to pixels are presentation.
- Group related data with alignment first, a rule second and a surface only when it defines a unit of interaction. No card around a page, no separate cards for adjacent rows and no repeated footers. A section title earns its space by naming the group.
- Use sentence case. Name the object or action directly. No instructions about how to click, aspirational empty states, eyebrows, decorative status lozenges, gradients, glow, illustrated emptiness, ticker avatars or permanently visible keyboard hints. Keep source citations, units, exceptions, budget consequences and validation. These affect interpretation or consent.
- Always design the narrowest panel first. Make the current task possible at 393 CSS pixels with one hand, at portrait text sizes, without rotating, precise dragging, hover or a page-wide horizontal scroll. Every operation has a keyboard path.
- Keep existing routes, query parameters, fragment targets, history, request boundaries, service permissions and mutation rules. Existing links remain valid. No new endpoint. No action starts an agent on navigation, inspection, selection or dismissal.

## Foundation

Use Tailwind 4. In the shared UI stylesheet clear the default colour, radius, shadow and type namespaces inside `@theme`. Expose the following roles as `--color-*`, `--radius-*`, `--shadow-*`, `--text-*`, `--font-sans` and `--spacing`. For example `bg-surface text-ink border-rule rounded-panel` and `flex items-center gap-2 px-4`. Set `--spacing: .25rem`. Use a small documented subset of multiples. Component classes own state selectors, including group, container, disabled and focus styles. Pages compose slots and set grid spans. No page-specific hex values or private copies of a control.

| Role | Value | Assignment |
| --- | --- | --- |
| canvas | #0B0E15 | Page, header, inputs, dark ink on primary |
| surface | #111620 | Panels, lists, dialog, opaque sticky cells |
| raised | #1C2331 | Secondary actions, field groups, table head, notices, tooltip |
| hover | #262F41 | Pointer hover on a row or neutral action |
| rule | #252D3B | Decorative separators and plot guides only |
| edge | #69768B | Required input boundary, zero baseline |
| ink | #F1F4FA | Text, figures and current navigation |
| secondary | #B6C0D1 | Navigation, legends, supporting prose and icons |
| quiet | #98A6BD | Dates, axes, citations, missing values |
| accent | #B3B9FF | Primary fill, focus, selected text, links, latest bar |
| tint | #262C50 | Selected index row, search match, pressed neutral control |
| gain / loss | #59DFC0 / #FF979F | Signed change, healthy and failed states |
| warn | #F5BF75 | Attention, renewal, third series |
| series / teal | #9377E0 / #57C7B2 | First and second data series, brand stroke |
| scrim | #05060AC2 | Modal backdrop |

Use tint with accent text and weight 550 for the selected segment. Use #333C59 for the assistant control on hover. Add a visible checked indicator in forced colours. Lighten the primary to #CFCCFF on hover. Use those two values as internal state values only. Keep quiet on canvas, surface or raised. Required boundaries use edge on canvas or surface. On raised use secondary for a required edge. Noninteractive rules carry no meaning alone. Use a two-pixel accent focus outline, two-pixel offset, inset within clipped rows. On an accent background use canvas then accent outside. Text meets 4.5:1 and meaningful marks, control boundaries and focus meet 3:1. Back lines with a dark stroke over other marks. Use shapes, line styles, sign, text and position so meaning survives greyscale. In forced colours use system controls, outline selection and preserve the plotted series distinctions.

Self-host Geist Variable from Fontsource under OFL, Latin plus required extended subsets for company names, with system-ui fallback. Use tabular numerals, normal case, optical alignment on the decimal or right edge. Use Lucide only, 18px at 1.75 stroke, 16px for inline status and table info, 20px for standalone controls. Retain the Solidus mark at 24px with a 20px, 650, −.045em wordmark (18px on phones). Icons inside named controls are hidden from assistive technology.

| Role | Size / leading | Weight and use |
| --- | --- | --- |
| caption | 13 / 18 | 400–500 metadata, legend, status, compact cells. Axes alone may use 12 / 16 |
| control | 14 / 20 | 400 supporting text, 450 table, 500–550 action |
| body | 16 / 24 | 400 fields and sheet text, 550 ticker and list emphasis |
| heading | 18 / 24 | 600 panel titles, mobile subject, −.025em |
| section | 24 / 30 | 600 subject, 550 compact figure, −.03em |
| display | 32 / 38 | 600 page, 550 figure, −.035em. Phone title 26 / 32 |
| reading | 17 / 29 | 400, 65ch limit. Phone 16 / 27. Paragraph gap 20 |

Sizes are rem equivalents at a 16px root. Text zoom must reflow. Avoid fixed-height text containers. Use 4 between related text, 8 between controls, 12 between compact rows or phone panels, 16 between panels, 20 for desktop insets, 24 between groups, 32 before a section or page, 48 for empty-state space. Exceptions are hairlines, focus offsets, glyph geometry and minimum hit boxes. Radii are 6 for inner segments, 8 for controls, 12 for surfaces and 16 for the exposed top corners of a sheet. The canvas is flat. Only floating content casts a shadow, 0 12px 48px #0006. Change colour over 120ms ease-out. No chart replay, spring, shimmers or animated reordering. Disable transitions for reduced motion.

## Anatomy and responsive layout

| | Phone through 760 | Tablet 761–1000 | Desktop from 1001 |
| --- | --- | --- | --- |
| Page gutter and top | 16 and 20 | 24 and 32 | 32 and 32 |
| Masthead | 52, wordmark, figure search where relevant, menu | 64, same actions | 64, wordmark, global links, figure search at right |
| Company index | Current subject button opens sheet | Current subject button opens dialog | Full-width links with a violet underline |
| Content | One column, 12 gap | One or two by available width, 16 gap | 12 tracks, 16 gap |
| Surface inset | 16, compact stat 12 | 20 | 20 |
| Action hit box | At least 44 × 44 | At least 44 × 44 | At least 36 × 36, 44 on coarse pointers |

Centre the shell within 1344 including gutters, giving 1280 usable at 1440. Global list pages use 1184 including gutters. Reading and editing respect the narrower measures below. The masthead scrolls off. Use safe-area padding on all exposed edges, including the home indicator under sheet actions. Never disable pinch zoom. Use dynamic viewport height and the visible keyboard viewport for constrained layers. At 200% zoom collapse by available space. Stack controls before shrinking text. At 320 retain a usable first column and at least one full value on a wide table. Set grid children to min-width zero.

The wordmark links to Companies. A keyboard skip link before it reveals on focus and moves to main. Global navigation is Companies, Projections, Runs. Mark Companies current throughout a company's pages. A small dot with accessible text “Run in progress” accompanies Runs while work waits or runs, also on the collapsed navigation trigger. Usage lives beside Runs' title. Layout templates live in Arrange. Use real links for routes and one accessible name for each navigation landmark.

A company header shows ticker as h1 and the full company name beside it or underneath on phones. Put the gap action and company ellipsis at the end. Let long names wrap with no clipping, keeping actions aligned to the first line. At the smallest width place the longer name on its own line. The action menu contains Favourite, Refresh and Arrange panels. Keep Research, Questions and Projection in the index and subject picker. When available, put Quarter update in the menu and show the offer above the panels. A currently running job or action requiring intervention earns one status row. No blank status strip.

On wide screens the company links share a horizontal row above the full-width content. Keep the current subject heading for screen readers only. Underline the active link in violet. Icons and the divider are reserved for the narrow-screen picker. On phone and tablet the index is a single heading with a chevron. Open all available destinations in the same order with the current one selected. Keep the company navigation and adjacent subject controls sticky as the document scrolls. On Overview place the reporting period switch with Financials below the quote and statistics. Leave 84px anchor clearance, measured again if the row wraps. When there is insufficient height to read below sticky controls, release them. The search glyph remains in the masthead. The company index sheet also offers Find a figure so a deep scroll never requires returning to the top.

## Composable UI

These are the public component contracts. The variants share typography and state handling. Unmentioned slots are omitted completely. Use native HTML first. For every interactive element give it a readable name, visible focus, disabled and pending behaviour where appropriate, and the same result for touch, pointer and keyboard. Screen readers hear a meaningful order even when columns collapse.

### Actions and navigation

| Primitive | Slots and variants | Interaction and limits |
| --- | --- | --- |
| Button | Leading icon, verb, optional trailing indicator. Primary, secondary, plain, destructive. Minimum 36 desktop and 44 touch, 12–16 inline padding, gap 8. | Native button, Enter/Space. One primary per decision. Primary uses dark ink on accent. Secondary uses raised. Plain uses accent with no fill. Destructive uses loss with an explicit verb. Hover, pressed, focus, disabled at half opacity, pending with spinner and retained width. Disable repeated submission, keep focus on pending. Keep an unavailable action focusable and show its reason beside it. Hide a repeated reason visually only in a compact row, retaining the accessible description. Apply the same rules to IconButton. Reserve the spinner for work in progress. Compact buttons may hide their icon at narrow widths. Use an anchor for navigation. |
| TextLink | Accent text for a link inside a row or paragraph. | Native link with visible focus and underline on hover. |
| IconButton | One square action, same hit boxes. Quiet, pressed toggle or destructive. Lucide and an accessible name including the object. | Enter/Space, title on hover/focus, pressed state announced on toggles. No icon-only irreversible choice or unfamiliar operation. Never place another button inside its hit area. |
| Menu | Trigger, optional title, action/link rows with icon, label, optional selection, group rule. Width 288, inset 8, anchored to end with viewport collision handling. | Use a button with expanded state controlling a popover of ordinary links and buttons. Enter/Space opens, Tab follows rows, arrows and Home/End move among enabled items, Escape/outside dismiss and restore focus. Close before opening another layer. Phone uses the same rows at 48 in a named sheet. No nested menus, forms or slide-out account drawer. |
| SegmentedControl | Named native radio group. Two to five mutually exclusive short values. Raised track with 3 inset, 6 radius inside. Equal widths for presets, content widths for frequency. | Tab enters selected option, arrows move and select, Space selects. Checked fill, focus ring, disabled option. A 44px label surrounds a smaller face on touch. Use a select when options cannot fit without wrapping or when labels are long. Never mix instant and staged changes in one group. |
| NavTabs and Tabs | Navigation links for URLs with aria-current and 2px accent underline. For an in-place view use a tablist with associated panels and a single tabbable selected tab. Minimum 44, gap 24 or 16. | Links use native Tab and Enter. In-place tabs support Left/Right wrapping, Home/End, Enter/Space to activate and Tab into the panel. Keep inactive content hidden and state intact. More than fits becomes the current-label picker. Never an invisible horizontally scrolling strip or a second row of tabs. |
| SectionHeading | Heading, optional period/state, trailing actions. Page, subject, panel and group use the shared type scale. | Static heading, unless it is the explicit subject picker. Keep actions separate from the heading. Wrap before overlap. Never repeat the heading in an eyebrow or explanatory subtitle. |

### Inputs, layers and feedback

Use a State when a failed read replaces a body. Use a Notice only when usable content remains beside it. ReadFailure makes this choice from `retained`. ReadState also keeps the last successful data through a failed refresh. Use Refusal for a rejected change and put each reason on its own line.

The gallery reserves in-place Tabs, Toast, the stale State and the resolved, unmapped, mismatch, not_reported and projected statuses. Mount the toast provider only where a transient confirmation is used.

| Primitive | Slots and variants | Interaction and limits |
| --- | --- | --- |
| FilterBar | Search and primary choices stay visible. | Apply other fields immediately inline. On a phone edit a draft in a sheet with Reset and Apply. Dismiss to discard it. |
| ShowMore | A labelled action after the list. | Keep rows visible while loading. When the action disappears after the last page, return focus to the list. |
| Choices | A fieldset with a visible legend and related checks. | Keep the group name and each choice's detail available to assistive technology. |
| FormDialog | Form body, error and fixed Cancel and submit actions. | Guard Enter and click during submission or while unavailable. A `done` result replaces body and footer together and focuses the confirmation message. |
| Field | Persistent label, input or textarea, optional unit, error. Search variant with leading icon, accessible name and native clear. Desktop min 40, touch 44 with 16px text. | Native editing, Enter submits single-line forms. Preserve multiline returns. Focus outlines the field. Read-only stays selectable. Associate errors, set invalid and focus first failed field on submit. Decimal keypad with signed input path where valid. No placeholder-only data-entry labels. |
| Select | Field wrapper, native select, right chevron with 36 reserved and 12 inset. | OS picker, arrows and type-ahead. Render selected, focus, disabled, invalid, loading. Use for bounded named choices, never as an unlabeled action menu. Let the OS draw it in forced colours. |
| Check | Native checkbox or radio, label and optional status or reason below. Group related checks with fieldset and legend. | Whole label is clickable, Space toggles, radio arrows choose. Unchecked, checked, mixed, disabled and focused remain distinguishable. Use for independent work and filters. Frequency uses the segmented variant. |
| Dialog | Named Base UI modal with title and Close, one scrolling body, optional fixed action footer. Standard 480 wide up to 80dvh, wide 1080 for inspection. | Phone bottom sheet up to 88dvh, width 100%, safe bottom inset. Header and footer never scroll. Use grid auto/minmax(0,1fr)/auto or nonshrinking flex ends. At short heights keep Close and let nonessential footer items wrap into body. No drag-only exit. |
| Notice | Inline status, warning or error with optional recovery action. Toast is its transient confirmation variant. | Announce progress and confirmations politely, urgent failures once as alerts. Inline persists beside affected content. Toast above safe bottom for about 3 seconds, no focus change and no required action. Never put error details only in a toast. |
| State | Empty, loading, failure, unavailable, stale. Keep title and replace only the affected body. Optional icon, concise state, retry or first action. | Keep working siblings usable. Reserve structure when loading and set busy. For refresh retain old data with its date. No fake numbers or simulated progress. Missing text and a measured zero are distinct. A first-use empty state gets one action. No duplicate page message. |

Every sheet and dialog opens with focus on its heading (programmatic tabindex −1) or its search field for a search task. Keep the rest of the app inert, contain Tab and Shift+Tab, lock background scroll and restore the page position. While submitting a change, keep the dialog open and make Close and Cancel unavailable. Otherwise close with the visible X, Escape, Cancel and a genuine outside press that starts and ends on the backdrop. Discard unapplied changes. Return focus to the invoker or its logical replacement after a rerender. A navigation choice instead focuses its destination. Replace content in one layer for a deeper task, preserving the original trigger and a Back path when needed. Never stack two modal backdrops. A menu leaves no focus ring on an arbitrary first destructive or navigation choice.

### Figures, surfaces and rows

| Primitive | Slots and variants | Interaction and limits |
| --- | --- | --- |
| Panel | Title, optional basis or judgment, named icons for notes or data gaps, table and expand when available, ellipsis, body and optional source notes. Open section on the canvas without a card border or fill. Header at least 48, gap 8. | Panel itself is passive. Only a Glance whose sole action is detail is one whole button. Explicitly label the action menu with its panel name. No duplicate headline on Trend, no universal toolbar below a card. |
| Stat | Label, value, comparator with actual period, optional five-point bars, optional state. Standalone or divided strip. | Static for output, button for opening the underlying panel. Use a definition list for static groups. For a missing value show only a short “Data gaps” cue that opens that panel’s notes. No decorative trend when data is missing. Remove bars before text could collide. Use the full accessible name for ROIC and EPS. |
| Status | Inline glyph plus word, 13 medium, gap 6. Neutral, accent, gain, warn, loss. One baseline, no filled capsule. | A static status is not in the tab order. An actionable status is a named button or link with full hit box. Pair colour with icon, text or explicit sign. Never allocate a badge to a category, ticker or repeated unit. |
| Disclosure | Native details/summary. Label, optional metadata, trailing chevron, body behind a rule. Minimum 44 summary. | Enter/Space toggles, Escape inside collapses and focuses summary. Closed state gets no extra body space. Keep a working step open until the user intervenes. Omit the chevron entirely if there is no body. No disclosure wrapping a page or a history of unrelated records. |
| Text | Support, note, quiet, strong and problem. | Use the same type and weight across rows, panels and dialogs. Preserve line breaks in a problem. |
| Facts | Named values in a definition list. | Align values across short pairs or stack each value under its label for longer text. |
| RowTable | Scan and open one record at a time, as in Companies and Runs. | Stack each record into labelled lines when its columns no longer fit. Keep independent actions reachable. |
| ListRow | Leading action, identity, supporting text, aligned amount or status, trailing action. Standard 52 min, run 64, directory about 76 desktop. | Use lists or semantic tables as appropriate. Primary link can extend over passive space. Keep favourite, retry, attention and remove separate sibling controls. Full row hover and focus-within. Phone switches to two or three lines and allows long text to grow. |
| DataTable | Named scroll region with caption or labelled heading, scoped row and column headers, optional group labels, unit, info and notes slots. | Sticky first column and header with opaque backgrounds and highest stacking order on the corner. Scroll horizontally inside the table, never the document. Keyboard focus on the region permits scrolling. Give each editor and info button its row and period name. See below. |
| ChartFrame | Panel body with interactive Legend, responsive Recharts plot, range and inspection. Tooltip shares the exact period-value list used by accessible inspection. | Preserve marks and series identities, allow toggling, range, hover/touch/key inspection and enlargement. Do not bind a horizontal swipe to a detail change. Never rely on the tooltip for the only route to a number. |

## Financial display

Headlines retain existing short formatting. Put the sign before the currency symbol, as in −$150M. USD in billions has one decimal, millions use whole millions, percentages one decimal, per-share USD two decimals, shares in millions one decimal, trades whole shares. Use mathematical minus and an explicit plus on growth. A percentage with only a prior value reads “↓ from …” or “↑ from …” with the actual prior period. Never compute a point change in the browser. Hide unavailable comparisons. Display — for missing, “not reported” for the distinct service state. If prior data is shown for a missing period, label it “Last known” and date it.

Use DataTable when the reader must keep the identity pinned while comparing aligned columns. This includes Projections and the runs in Usage, even when each identity is a link. Declare text columns as words, left-align them and let them wrap. Keep a missing-value explanation quiet and aligned with its numeric column.

Table order is newest first for historical statements and chronological from the base year for a projection. Preserve service order for peer, trade and non-time columns. Right-align numerals. Keep the latest column's text in accent with slightly greater weight. Keep the rule between pinned labels and scrolling values. Use 14px type on desktop, 13px in a narrow table, about 44–48 per row. The row label is a two-column grid with flexible text and a fixed 44px info slot on touch, 36 on desktop. Reserve that slot even on a row without an explanation. No icon after the last word of a label. Allow whole words to wrap. Use short equivalents only for standard metrics with the full accessible label. Keep as-filed names intact.

On a 393 phone the 361-wide panel has a 164px fixed column and two 78px minimum numeric columns plus a partial next column. Each missing-state cell may wrap to two lines. Use at most 72dvh for the scroll region on very long tables. Keep sticky labels in view when a field or linked row is focused, with scroll padding for the frozen boundaries. Large text may reduce the visible periods to one. In the quarterly comparison fit the two columns without scrolling at normal size. Put the unit in the corner, specific exceptions in the row, the full basis and exact dates in accessible headers, and filed or computed notes under Notes. Preserve signs and supplied cell text. Do not truncate digits.

Fine, Passed, Done, On track and Resolved use check-circle and gain. Watch, Needs renewal, Budget reached, and Unmapped use triangle, refresh or alert with warn. Concern, Failed, Behind, Withheld and Mismatch use octagon, X or down with loss. Ahead uses up and gain. Waiting uses a clock. Running, Working and Loading use a partial circle with accent. Cancelled uses a barred circle. Missing, Not written, Not reported and No data use a dashed or empty circle. Computed and Projected use descriptive text with an equals or outward arrow. Show the original period beside renewal in every context.

## Panels and navigation through figures

The service's template, user order and stored level win. Fit adjacent Glances four across desktop, two across narrow screens, one at the smallest widths or large text. A lone Glance gathers its label, value, bars and comparison in one compact line when space permits. Align supporting figures in an open row between horizontal rules. Give charts six tracks each when each has at least 440px, a single chart all twelve, tables and All data all twelve. Overview charts span the full width. Use violet and blue (#79ACF7) for paired bars, teal and amber for the margin lines. An explicit arrangement always wins. No masonry, forced empty grid cells or visual order different from keyboard order.

Glance is a headline and comparison with up to five observations, or the lead row if there is no headline. Tapping the stat opens detail without editing the saved page. Trend shows a chart or the existing semantic preview rows. All data keeps a chart when available and adds its complete figures and supporting rows. On the panel ellipsis put a named three-way Glance / Trend / All data selection, Explain, Judge this or Judge again, any existing judgment and Arrange panel. In compact detail show the same choices. Choosing a level keeps the panel top and keyboard focus in view, persists through the existing layout operation and reports a failure there. Arrange also edits the level. This replaces the tiny slider and ambiguous plot swipe. A matched search row can open All data for the visit without overwriting the preference.

Default the four Statements tables to All data. For an explicitly chosen preview use the current preview row definitions by meaning. Income shows revenue, gross profit, operating income, net income and diluted EPS. Balance shows cash, current assets, debt, liabilities and equity. Cash flow shows operations, capex, free cash flow, repurchases and dividends. Quarterly results show revenue, gross margin, operating margin, net income, diluted EPS and free cash flow. Latest quarter uses operating income there and adds operating cash flow. Preserve all supporting rows in All data, including unavailable lines. A new panel supplies slots and content to the same frame and registry. No custom screen controls per chart type.

### Plots

- Keep grouped and stacked bars, lines and combinations. Time goes left to right with newest visible. Preserve the current identity and dash pattern of each series. Map violet to series and accent, green to teal and gain, amber to warn. On Overview, gross margin is a solid teal line and net margin is a solid amber line. Keep the existing mark value labels and their collision checks. A bar chart can use a lighter final mark in the same family. Negative stacks start below zero. Keep a visible zero baseline, leave missing values missing and never bridge nulls. A single supported period still draws. Use round actuals and an amber diamond only for an available assumption.
- Plot height 416 in a wide row, 320 in smaller spaces, the available viewport height when enlarged. Side-by-side charts share header and legend heights so their plots start and end together. Stacked charts size independently. Reserve measured axis gutters, short labels and dashed guides. Currency ticks have $ and scale, percentages have %. Use separate scales for different units, left for a sole remaining axis, and refit the displayed range. Thin ticks and optional point labels before collision. Preserve the latest period. Avoid repeated numbers at intersecting lines.
- The unboxed legend precedes the plot. A square denotes a bar, a stroke matches a line. Use full spoken labels and include units whenever ambiguous. Wrap to a two-column grid at narrow widths, span both columns for a long sole series. Buttons expose pressed state. Strike off muted labels and hollow the swatch. Retain at least one visible series. Offer Show all when filtered. Preserve identity, dash and colour when toggling. Missing whole series live in a dated availability disclosure or relevant gaps, never as a row of zeros.
- Show the latest five fiscal years initially. Horizontal scrolling or dragging pans the plot. Pinch around the pointer to zoom. Keep navigation on the plot with no toolbar. Double-click resets the view. Page Up and Page Down pan, plus and minus zoom, F fits all and zero resets. Remember the view per company, panel and frequency across expansion.
- Start Overview with a dated daily price, change since the preceding session, a full-width violet area chart on the canvas without a card border, previous close, 52-week closing extremes and trailing revenue, net income and diluted earnings per share. Show one calendar year by default when available. Under each price plot pair periods with signed price returns, including only covered intervals. Highlight the selected interval with a subtle violet tint. Let this row scroll horizontally when narrow. The daily view connects the previous and latest close. Full chart fills the viewport and shares the visible window and selected indicators with Overview. Both share a legend with independent visibility and removal controls. Keep one series visible. Match the stroke and dash to the plotted line. Offer long-term fundamentals by default and the full catalogue through search. Presets save indicator choices by name in this browser across companies. Overlay financial series as steps on the price timeline from each fiscal end. Share scales for like units and keep the price axis on the right. Show values and fiscal dates together at the crosshair. Apply selections immediately.
- Show a worked formula above its inputs with emphasized operators, a horizontal fraction bar for division and a separate result. Preserve the original expression for screen readers.
- Inspect via hover, tap or keyboard focus. A restrained vertical guide anchors an opaque tooltip in the freer side of the plot, away from the finger. Show the real period, series marker, name, exact value and unit. Left/Right moves one observation, Home/End reach extremes, Escape clears inspection. Speak the period and list together through a polite status. Tap again or outside clears it. Keep pan-y and pinch zoom. Data table expands exact values beneath the plot and changes to Hide table. Expand fills the viewport, keeping the chart above the table. Keep controls and the tooltip clear of data points.

## Page specifications

### Companies

The first action aligned with the title is Add company. The search directly beneath filters saved companies by name or ticker. Desktop places Depth and Needs attention beside it. Tablet retains them where they fit. Phone keeps the search and a filter button opening the two choices with Reset and Apply. Give a nondefault filter a selected state and accessible value. Keep the current query, filters, focus and scroll on return.

One list in service order with favourites first. Do not rank, sort or derive totals. Use aligned columns for star, ticker over name, five-year revenue bars, revenue over fiscal year, signed YoY, research depth over refresh date, status, link affordance. If supplied, show the base-case return with a link to the projection. On tablet combine date with status before dropping a column. On phone keep the star, identity, bars, right-aligned revenue over growth, then depth, fiscal year and the attention action. Under 370 or at large text remove the miniature before the amount. Put last refresh, exact comparisons and complete warning and attention sentences in row detail where space is tight. The label “Gaps” applies to source, mismatch and breakdown issues. Use the actual renewal, queue or failure instead when that drives attention. Use quiet text and icon for Gaps. Reserve amber for failures, warnings, renewals or a queue waiting on the owner.

**Base case.** Keep a projection link visible at every width. In a stacked row add one line below depth and status, aligned with the ticker. Put “Base +8.4% a year” on the left and a quiet “Tracking” action on the right. Use the actual signed annual return, “Not valued” for an unvalued case and a dash for an absent result. On a tablet with columns but no room for Base case, place the link under the company name. Use the separate Base case column when it fits. The notes dialog repeats the return and lists all supplied tracking counts by name. Make it reachable even from an up-to-date row. When a warning or notes action already opens it, omit the extra Tracking action.

**Concurrent activity.** Keep Waiting or Running visible as a passive status followed by the separate Warning or notes action. Give Warning priority over a notes count when both exist. The dialog contains both the warning and every attention sentence. Allow the status pair to wrap together in its own cell, right aligned when stacked. Never replace an unresolved warning with a job status. Keep each action a separate 44px touch target above the row link.

Add company opens a separate SEC search with focus in the field. Each result shows ticker, full name and Add, Open or Loading. Keep the query while work is pending and surface a new load immediately with name and actual job state. Show no invented bars, dates or dollar values for loading companies. A failed load shows the short reason and Retry on its own row. A refresh retains prior figures and date. An empty library offers Add company. Empty filters offer Clear filters. Handle searching, API errors and no SEC matches independently.

### Company

The subject picker and period switch share one row. On phones place the full fiscal period and end date on a caption line below, aligned to the left gutter. On tablet and desktop put the same caption immediately before the switch. Omit the date only when the service has none.

| Subject and fragment | Default sequence and layout |
| --- | --- |
| Overview · overview | Pair revenue and margins with the latest revenue-to-net-income waterfall. Follow the four Glances with cash and debt history beside the estimated capital structure. Pair the dated valuation summary with annual P/E and P/S on one scale, then show Latest quarter. Keep the trend full width when its companion lacks data. Finish with research alongside questions and the composer, stacked on smaller screens. Omit the empty question list. |
| Growth & returns · growth-returns | Growth and Returns paired, then Per share, Returns and leverage, Compound annual growth. Long growth legends can omit a repeated comparator when the period basis is named once. |
| Cash & debt · cash-debt | Debt and cash beside Free cash flow and margin. Cash spent spans the width with its original stacked marks. Where the cash went follows. No debt series is drawn when unavailable. |
| Sales mix · sales-mix | Segment, product, channel, region. For each, annual stacked bars beside latest member amount, share and named growth comparison. Stack plot then table below 1200. Swatches match across both. Range and hidden series leave the latest table unchanged. All data adds history. Show a missing breakdown in place. |
| Statements · statements | Income statement, balance sheet, cash flow and quarterly results. Use wrapping links with a selected state to show one statement at a time. Open the full chronological bar chart with table notes from a numeric row label and keep Explain separate. Trends keep key rows, All data the full width and all lines. |
| Peers · peers | Linked tickers with individually named Remove controls and Add peer opening ticker search. Preserve queue state per peer. Follow with full-width growth, margins, returns comparisons. Pin metric names, keep each peer's actual fiscal year end. |
| Insiders · insiders | Full-width open-market purchases and sales. Pin person, then role, quantities and average prices on each side. Name the filing range, whole shares and USD per share. Use local scroll on narrow widths. |

Show subjects with content, always Overview and Peers. Keep the default links, panel fragments and fallback to the first available subject. Preserve mounted panels, frequency, chart range and detail across Back, Forward and subject changes. The fixed research, questions and peer controls stay out of Arrange. The header's period group updates eligible panels in one action. Annual uses the preceding fiscal year. Quarterly uses the same quarter a year earlier for flows and the preceding quarter end for balances. Always label the actual comparator. Flag fixed annual panels in a mixed view. Replace the switch with actual basis when nothing follows it. Latest quarter names both quarters and the end date. Do not relabel an annual result as quarterly.

**Find a figure** opens one search dialog across visible panels, series, common aliases and rows. Show the matching line, panel and subject. Exclude hidden content. Enter or selection opens that subject, switches to the compatible basis if needed, reveals the row, outlines it briefly and focuses the result. A miss offers the query and a clear action. Escape restores search focus. Keep the same destinations from the company subpages.

**Gaps and explanations.** The count action opens service groups with their own sentences, one disclosure per group and a list of affected items with exact fiscal years. Leave the first open. No wall of warning copy on the page. A panel-specific warning opens only that panel's relevant notes with a route to All gaps. Keep the prior closing attempt's date and outcome. Offer Close gaps only with unresolved gaps and no active closing run. It opens the budget confirmation. Explain on a panel shows related concepts as short disclosures with one definition open. A row info button opens that figure directly. Include the definition, why it matters, caution, calculation or worked example when supplied, history and peers with units. Omit absent sections. Keep term explanations reachable from corresponding statuses. Do not fetch an explanation before it is opened.

**Refresh and quarter update.** Refresh shows job state, warning or retry at the company header and keeps the prior data readable. Present a pending Quarter update in the actions menu and as a compact offer when returned and no run is active. Open a grouped checklist of sections, judgments and waiting KPIs, initially checked. Show the original period, new or renewal state, annual note and estimated budget. Continue to the shared run confirmation with the exact choices. Back retains edits. After start show progress, budget, steps and Stop run. Keep company links with a named run visible, including a finished result. Invalidate affected views as existing hooks do.

### Company assistant

Ask opens a company-scoped workspace. At wide widths the assistant occupies a separate, independently scrolling column. On tablets it docks below the data and can expand. On phones it fills the visible viewport, including when the keyboard opens. Keep the underlying page inert. Use one header with the ticker and current topic or view as a menu, search and Close. Show the date once per conversation and tint the question and follow-ups to distinguish them from answers. Centre the icon, title, ticker and close control on one axis. Keep the question and its send arrow inside a single border. Grow the field with the draft and preserve drafts across views of the same company. In the assistant, open the latest answer, reveal search on request and pin the composer below the independently scrolling history. Follow up names the question in the composer until cancelled or sent.

Anchor a compact “Ask in side chat” action below highlighted answer text, flipping above near the viewport edge. On touch, tap the highlight to reveal it. In full Questions use “Ask about selection”. Leave the native selection menu available. Show the passage as a two-line preview with an accent rule and a remove button. Removing it keeps the draft. Send the full passage as a block quote with the follow-up and show it above the question in history.

Actions reuses the existing research, judgment, projection and verdict confirmations. Activity holds the full run including stop, budget and steps. Keep the current step or outcome in the company toolbar when the assistant is closed. Opening a judgment from a wide panel keeps the chart interactive beside the reason and sources. In a dialog or on a phone keep the judgment in a dialog.

### Research and Questions

Keep the same company header and index. Research has Reports and Judgments URL links, Research again or Judge again and Questions. On phone secondary actions move to the subject ellipsis. Use a central reading column of at most 65ch and a 256px sticky contents column at wide widths, 200 where space permits. On tablet and phone show Contents beside the two section links and open a named index with active report. Use the full available width for prose. Select one article with a next-section link, restoring the report fragment and focus. Initial reading opens the verdict when written or the first passed report. Keep every missing item in Contents. In the sticky index and the phone sheet, keep the full title on the first line and put a 13px status with its glyph beneath it, aligned with the title. Show “Withheld”, “Not written” or “Needs renewal” when applicable. A passed, current report has just its title. Use the shared status colours and keep the active link treatment on the entire entry. Include the state in the link's accessible name. The order remains Verdict, The business in simple words, What protects the business (moat), Business, Customers, Competitors, Strategy, Risks, Management, Capital allocation, Trends across earnings calls, then eight calls newest first. Keep a direct link to that group. Explicit links always take precedence.

Show title, actual period and state above text. Passed shows the article with emphasis, lists, quotations and restrained bracketed sources. Place referenced panels between paragraphs at Glance with period and an original-panel link. Withheld shows the findings and count without the text. Not written has no body. Keep renewal on the item with its original period and Confirm unchanged wherever allowed. Announce newly read results. All nine standard judgment targets appear together with their levels, followed by additional supplied judgments. Missing entries have no disclosure. A written judgment opens reason, period, evidence, findings if applicable and allowed renewal action. Passed judgments also get a marker directly on the target panel, statement, KPI or line. The marker opens the same reason and a link to the reading position. Overview links into the same anchors.

Questions uses one centred reading column, full phone width. Place the new-question field and Send first, then a filter for question and answer text, then groups by latest activity. A summary contains the original question and latest date. Only collapsed summaries show a follow-up count and any pending or exceptional state. Filtering expands matching groups and restores prior disclosures on clear. Each group presents its answer and all follow-ups chronologically one level deep. Preserve the original question ID. Keep each answer with its sources or outcome. Omit per-message dates, sequence numbers, completion badges and run links. Keep Send again for failed, cancelled or budget-limited entries. A single Working indicator opens Activity in the assistant. Retry keeps position. End each answered group, including partial answers, with a uniquely labelled follow-up field and Send follow-up. Include a return to the new question below history.

Allow one active reply per company. Keep drafts editable and explain why sending is unavailable when the owner types. Send clears only the submitted draft and filter, promotes and opens that group, focuses its summary or new follow-up heading, and announces progress and completion. Never move focus again on arrival. The latest questions and composer on Overview use the same flow.

### Projection and Projections

On the company page keep All projections opposite the subject. If missing, one empty panel offers Propose a projection or the actual refusal. No speculative chart. Confirm a proposal with its real budget, then follow that run. Existing projections offer Propose again. Keep the stored state and settlement date visible, with a link to Questions for settlement. Never add a standalone Settle action.

Use a three-column comparison in Bull, Base, Bear order. Give annual return the strongest weight. Line up final-year share price, revenue in USD millions and EPS beneath with one row label per metric. Keep the three returns together even at 393, with the smaller values in a shared table below at narrow widths. Negative returns have a minus and loss colour. Include supplied warnings. Keep verdict conclusion, fundamentals, management, current returns and returns note distinct from the projected cases. Show missing, findings, renewal with original period and changes since verdict explicitly. Get the verdict waits for settlement. Read the verdict links to the Research verdict fragment.

Place the projection and tracking immediately below the comparison, before the verdict and reasoning. Highlight the selected case column and let its heading select the case. Keep direct links to each available section. Bring the compact case switch into view when the comparison headings scroll away. Separate counterevidence from the rationale and give assumption bases a second column where space permits. One Bull / Base / Bear group defaults to Base and controls both the tree and tracking. Display reported base year then projected years in service order, derived figures and final-year-only price and return. Freeze names, indent dependencies by 8 up to four levels, retain units, formula and accessible input links that focus the referenced row. Only a supplied projected assumption cell is editable. Open its labelled numeric editor in place on desktop and tablet or a compact sheet on phone, showing case, year and stored unit. Save through the existing operation and display the recalculated response. Cancel discards. No browser arithmetic or rounding of stored inputs. Keep case-specific no-values and failure states.

Tracking aligns assumption, fiscal period, assumed, reported and status. Include completed year and in-progress trailing period with exact quarter, rule and missing/not-tracked state. Tablet and phone stack the tree, tracking, verdict and reasoning with independent local table scrolling. Keep the case group in view.

Global Projections has company search, case, tracking and minimum return filters. Use one row on desktop, wrapping on tablet, search and case plus a filter sheet on phone. Each row links to the company projection with selected return, projection state and tracking counts from the service. Freeze company on phone. Keep rule, no results versus no projections, retry, loading, Load more and announced result total. Focus the list when the final pagination control goes away.

### Runs and Usage

Runs is a single chronological list, newest first. Align company, kind, outcome, creation time, estimated cost and navigation affordance. Tablet combines ticker and kind. On phone put ticker and kind opposite status, date and time opposite cost on line two. Use one divider between records. Show older runs at the end. Preserve loaded pages, position and focus when returning. A link with a run ID loads it independently even if it is outside the first page.

Opening a run gives it the whole content area with a back link to Runs and Usage. Keep the company and kind as the title, Stop run or Continue as appropriate, the real outcome, dates, result, estimated amount and budget together. Use created, started, continued and ended fields as labelled, since steps can predate the latest start. Never derive a total by adding events. Keep the cost estimate explanation once. A full-width estimated budget meter saturates at the limit, always displaying actual spend, even if higher. Show the failure and offer a direct jump to its step. On desktop keep findings and token usage beside the work, with complete text one action away. On tablet and phone use Findings and Usage at the top and the full-width step list. No long technical text before the outcome.

Keep all steps available in service order. For long runs provide direct jumps to failed/current work and a status filter including waiting and done. Failed and working steps open first. Keep the owner's disclosure choices as work streams. Each step has a fixed state slot, plain-language action, secondary agent name when present, actual time if available and a disclosure only for real detail. Use step names from the existing formatter. Within a step align timestamp, action and target on a thin vertical rule. Left-align the target in the next column immediately after the action. Allow a long target to wrap under its action. Show only safe, already supplied target fields such as the company, peer or document title, never raw arguments. Show text events, failed tool answers, step errors and recorded findings in sequence. Allow old events to be paged in. Do not autoscroll while reading earlier work. Token usage discloses model, input, output, cache read and cache write in aligned rows. For an empty step list retain the result.

Start run opens a single confirmation with the specific operation, company and target, meaningful scope, annotated estimated USD budget and one Start run button. Read the default and cap from run kinds. Accept a positive amount up to the allowed maximum. Continue after a budget stop asks for a further amount limited by remaining capacity. A failed run with sufficient budget can continue directly. Preserve the refusal and the value on error. Keep Stop available while waiting or working, then Stopping without duplicate submission. Do not offer Continue after cancellation or completion. Restore focus if a state change removes an action.

Usage keeps a company filter in the URL, one estimate disclaimer, overall totals, totals by company and kind, then individual runs. Desktop uses full-width numeric tables with model breakdowns and run links. Tablet stacks tables within the available width. Phone keeps overall estimated spend and run count together, then independently scrolling tables with pinned identity. Preserve all token categories, per-run outcome, dates, filters, pagination, empty, retry and pending states.

### Arrange and Layout templates

Enter Arrange on the current subject. Keep heading, Reset where available and Done at the top. Desktop puts the order list and picked panel editor side by side, with a sticky editor. Tablet uses the same split while the list retains a full title and three action targets, then stacks. Phone uses one list with handle, flexible name and always accessible up/down buttons. Selecting the name opens its editor as a sheet. Closing the sheet keeps the draft. The subject picker includes all seven, even empty destinations. Highlight selection with tint and accent edge and the drag destination with a dashed outline.

The handle supports desktop dragging and keyboard arrows. Touch activates after 260ms hold, prioritising vertical scrolling after 5px movement before activation. Drop at the row under the moving centre, Escape cancels. Adjacent move buttons have explicit object and direction names. Disable at bounds, retain focus and announce the new position. No other gesture reorders panels.

Edit title, detail level, destination subject, visibility and eligible company-panel deletion in the same draft. Move appends to the destination and follows it. Hidden panels are a named disclosure with Restore to their own subject. Reset restores defaults in the draft. Done saves the changed layout then the marked deletions and returns to the selected subject. Keep a recoverable draft on failure. Confirm discarding unsaved changes before switching scope, template or abandoning the draft. State the actual consequence of changing templates.

The Layout template group contains current template, Apply to (This company by default or the shared template), Save this page as a template and Manage templates. Shared scope shows the affected company count on Save, with no hiding or Reset. Make clear when only the saved layout will be copied, and offer to use the new template after saving. Preserve the existing confirmation for overwriting local customisations.

Layout templates is a centred list. Create template shares the title row. Desktop rows contain name, default state, panel and company counts, Copy and an action menu. Tablet allows counts below the name. Phone stacks metadata and moves all actions except Create into the row menu. Keep rename, copy, Make default and permitted delete, respecting the existing usage and default restrictions. Use the same named dialog for editing and explicit confirmation for deletion. Return to the updated row.

### Not found

Keep the global shell and a narrow, left-aligned heading with the actual error and Companies link. On tablet and phone use the regular gutter and full available width. A missing company includes the requested ticker. For a recoverable fetch error retain context and Retry. Never manufacture an empty company or projection for a network failure.

## Tailwind reference

```css
@theme static {
  --color-*: initial;
  --radius-*: initial;
  --shadow-*: initial;
  --font-*: initial;
  --text-*: initial;
  --spacing-*: initial;
  --breakpoint-*: initial;
  --spacing: .25rem;
  --breakpoint-small: 368px;
  --breakpoint-medium: 761px;
  --breakpoint-wide: 1001px;
  --breakpoint-large: 1200px;
  --container-spark: 9rem;
  --container-period: 12rem;
  --container-stat: 14rem;
  --container-two-stats: 20rem;
  --container-range: 21rem;
  --container-middle: 22rem;
  --container-actions: 23rem;
  --container-legend: 26rem;
  --container-plot: 28rem;
  --container-pinned: 30rem;
  --container-table: 34rem;
  --container-four-stats: 52rem;
  --container-pair: 56rem;
  --font-weight-strong: 550;
  --font-sans: 'Geist Variable', system-ui, sans-serif;
  --color-canvas: #0B0E15;
  --color-surface: #111620;
  --color-raised: #1C2331;
  --color-hover: #262F41;
  --color-rule: #252D3B;
  --color-edge: #69768B;
  --color-ink: #F1F4FA;
  --color-secondary: #B6C0D1;
  --color-quiet: #98A6BD;
  --color-accent: #B3B9FF;
  --color-tint: #262C50;
  --color-gain: #59DFC0;
  --color-loss: #FF979F;
  --color-warn: #F5BF75;
  --color-series: #9377E0;
  --color-blue: #79ACF7;
  --color-teal: #57C7B2;
  --color-scrim: #05060AC2;
  --color-selected: #333C59;
  --color-accent-hover: #CFCCFF;
  --radius-inner: .375rem;
  --radius-control: .5rem;
  --radius-panel: .75rem;
  --radius-sheet: 1rem;
  --shadow-floating: 0 12px 48px #0006;
  --text-caption: .8125rem;
  --text-caption--line-height: 1.125rem;
  --text-control: .875rem;
  --text-control--line-height: 1.25rem;
  --text-body: 1rem;
  --text-body--line-height: 1.5rem;
  --text-title: 1.625rem;
  --text-title--line-height: 2rem;
  --text-title--letter-spacing: -.035em;
  --text-heading--letter-spacing: -.025em;
  --text-heading: 1.125rem;
  --text-heading--line-height: 1.5rem;
  --text-section--letter-spacing: -.03em;
  --text-section: 1.5rem;
  --text-section--line-height: 1.875rem;
  --text-display--letter-spacing: -.035em;
  --text-display: 2rem;
  --text-display--line-height: 2.375rem;
  --text-reading: 1.0625rem;
  --text-reading--line-height: 1.8125rem;
}
```
