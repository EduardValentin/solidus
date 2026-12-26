# Solidus visual spec

`web/src/ui/tokens.css` holds these values in a single root block. Shared panel styles and controls own presentation, keyboard behaviour and states. Production pages own routing, data and business rules.

## Colour

Use WCAG AA contrast. Check normal text at 4.5:1, large text at 3:1 and meaningful chart marks and control edges at 3:1 against adjacent surfaces. Use the WCAG method for the DOM contrast audit. The current tab keeps its violet fill and underline, with a control edge against the header.

Dark theme. Page, header, panels and controls form successive surfaces. Put the glow at the top left of the first chart. Use border for divisions, edge for controls, accent for links, current for the newest table column and focus for the keyboard outline.

`--color-scrim` #05040bcc · `--color-page` #0d0c12 · `--color-header` #121118

`--color-panel` #191820 · `--color-hero` #1b1926 · `--color-glow` #302347

`--color-control` #1e1c28 · `--color-active` #302744 · `--color-hover` #393148

`--color-border` #34313f · `--color-edge` #868096 · `--color-text` #faf9ff

`--color-muted` #b8b5ca · `--color-accent` #c7afff · `--color-focus` #fff

`--color-fine` #73e5ce · `--color-watch` #ffca81 · `--color-concern` #ff99ac

`--color-info` #c7afff · `--color-positive` #17312e · `--color-caution` #382c21

`--color-negative` #3c2330 · `--color-neutral` #302843 · `--color-series-one` #896bdb

`--color-series-two` #56c2af · `--color-series-three` #ffc577 · `--color-latest-one` #c8a9ff

`--color-latest-two` #80f8e5 · `--color-latest-three` #ffcf85 · `--color-margin` #79f5dd

`--color-dividend` #ffcd87 · `--color-axis` #c4bfd5 · `--color-grid` #484552

`--color-label` #e6deff · `--color-backing` #211c30 · `--color-outline` #171421

`--color-brand` #9870fa · `--color-thumb` #c4a4ff · `--color-track` #aaa2bb

`--color-handle` #2c293a · `--color-picked` #322849 · `--color-current` #282338


`--color-tab` #dacaff · `--color-legend` #d7d4e4 · `--color-newest` #dccbff

`--color-year` #e1cfff · `--color-hero-edge` #49405d · `--color-star` #d0cce2

`--color-progress` #bc9aff · `--color-slider-edge` #483668 · `--color-slider-line` #9991af

## Type

Ship Inter under the SIL Open Font Licence. Use tabular numerals throughout. Use heading weight for figures and panel titles, label weight for controls, title weight for page titles. Use heading size for reading text. At panel widths through 440px use the small figure size.

Keep headlines consistent at every detail level. Round dollar amounts in the billions to one decimal in billions ($7.6B for $7,563 million). Give per-share amounts a dollar sign and two decimals ($2.10), and statement share counts one decimal in millions (1,481.0M). Keep trade quantities in whole shares. Show financial percentages with one decimal, including 46.0%. Use whole percentages for progress and chart axes. Use smaller unit letters on panel figures. Keep the underlying precision in evidence and tables. Use the mathematical minus sign for negative numbers (−64), including in tables, axes and inspection values. Pair gains and declines with signs or words and the fine and concern colours. Use muted text for secondary labels, periods and notes.

`--font-caption` 12px · `--font-note` 13px · `--font-control` 14px

`--font-body` 15px · `--font-heading` 16px · `--font-brand` 23px

`--font-title` 32px · `--font-figure` 30px · `--font-feature` 38px

`--font-small-figure` 26px · `--font-axis` 11.5px · `--font-family` Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif

`--weight-body` 400 · `--weight-label` 550 · `--weight-heading` 600

`--weight-title` 700 · `--leading-body` 1.45 · `--leading-title` 1.2 · `--leading-reading` 1.65


## Spacing

Use the scale below in CSS pixels. Page padding is 32 on desktop, 20 through 1090 and 12 through 670. Centre the navigation on desktop. Between 671 and 850 centre it in the space beside the wordmark. At 670 and below, navigation wraps under the wordmark. Centre single-column pages at up to 880 wide. Research has a separate contents column on wide screens. Keep targets at least 48 square, separated by 8. Outline keyboard focus by 3 with a 2 offset. The wordmark skips to main content. Preserve zoom. No motion is required.

`--size-tile` 320px · `--size-quote` 78px · `--size-swatch` 3px

`--size-hairline` 1px · `--size-header` 72px · `--size-dot` 7px

`--size-tag` 30px · `--size-mini-phone` 84px · `--size-company` 205px

`--size-state` 220px · `--size-plot` 270px · `--size-spark` 145px

`--size-scroll-inset` 140px · `--size-row-label` 130px · `--size-label-limit` 230px

`--size-popover` 460px · `--size-phone-label` 107px · `--size-renewal` 100px

`--size-search` 240px · `--size-number` 110px · `--size-tree-label` 135px

`--radius-tag` 7px · `--radius-control` 10px · `--radius-panel` 18px

`--size-target` 48px · `--size-content` 1344px · `--size-reading` 880px

`--size-order` 720px · `--size-slider` 78px · `--size-mark` 60px

`--size-mini` 102px · `--size-icon` 18px · `--size-focus` 3px

`--size-row` 8px · `--size-phone` 670px · `--size-compact` 1090px

`--space-2` 2px · `--space-4` 4px · `--space-5` 5px

`--space-6` 6px · `--space-8` 8px · `--space-9` 9px

`--space-10` 10px · `--space-12` 12px · `--space-14` 14px

`--space-16` 16px · `--space-18` 18px · `--space-20` 20px

`--space-22` 22px · `--space-24` 24px · `--space-26` 26px

`--space-32` 32px · `--space-40` 40px · `--space-64` 64px


Keep the native select. Reserve 40 on the right and centre the chevron vertically, inset 16. Draw it on the wrapper with an 8 square and two 2-wide edges. Pass pointer input through to the select. In forced colours use the system arrow and highlight outline. A closed disclosure has no vertical card padding beyond its summary row.

## Company page

Keep company name, ticker, the data-gap count, Arrange and the period choice in the same header on every tab. Keep Research and Questions on their own pages. Show the count in amber. Open a dialog listing affected figures and periods on request. List each line item or breakdown with its years under the sentence that says what is wrong with it, and count the entries. Show a group of up to five in full; fold a longer one behind Show all with its count. Put Close gaps there with the result and date of any previous attempt. Offer it only when gaps remain and no closing run is active. Confirm the estimated dollar budget before Start, using the existing run dialog. Show progress when a run starts. Put the specific warning next to the affected figure as well. A long list of gaps never pushes the figures down.

### One subject per tab

Show one tab at a time. Use this default order, with the most useful comparison first and supporting tables last. The 30 panels each have one home.

| Tab and address fragment | Panels in reading order |
| --- | --- |
| Overview `#overview` | Revenue, operating margin, return on invested capital, free cash flow, revenue and margins, latest quarter |
| Growth & returns `#growth-returns` | Growth, returns, per share, returns and leverage, compound annual growth |
| Cash & debt `#cash-debt` | Debt and cash, free cash flow and margin, cash spent, where the cash went |
| Sales mix `#sales-mix` | Revenue by segment, product, channel and region |
| Statements `#statements` | Income statement, balance sheet, cash flow, quarterly results, then the three statements as presented |
| Peers `#peers` | Growth, margins and returns beside peers |
| Insiders `#insiders` | Open-market purchases and sales |

Use one sticky tab bar under the company header. Reserve the filled tab for app navigation. Company tabs use text and a 3px violet underline for the selection. Place Find a figure at the end as a separate action. Through 800px, lay out the seven labels and search in two rows of four. Keep all labels visible and allow wrapping at larger text sizes. Keep the 48px targets. Start each tab with its heading and period, followed by the same grid. No accordions. Statements adds a native Jump to statement list that focuses the chosen table panel clear of the sticky bar. Show short previews with row headings and the newest column first. Use All data for every row.

Use a named tablist, buttons with tab roles, selected state and controls, and corresponding named tabpanels. Only the selected tab is in the Tab sequence. Left and Right wrap focus, Home and End focus the ends, Enter or Space selects. Tab continues to search and then the visible panel. Hide inactive panels from both layout and assistive technology. Selection writes the fragment once. Back, Forward, reload and shared links restore it. An unavailable tab falls back to Overview.

Find a figure searches visible panel names, series, common abbreviations and table rows across all tabs. Show the destination in each result. Selection activates that tab, reveals the figure, opens All data for a matching row, highlights it and moves focus to the result region. Escape returns focus to search. Exclude hidden panels. Preserve each panel’s detail and chart settings across tab switches.

### Periods and comparisons

Annual uses the prior fiscal year. Quarterly compares flows with the same quarter a year earlier and balance-sheet amounts with the previous quarter end. Always name the actual comparator, for example “Up 0.2% vs FY2025”, “Down 4.3% vs FY2026 Q1” or “Down from $7.6B vs FY2026 Q4”. A missing comparator leaves the change out.

The switch updates eligible figures, charts, tables and the dated heading together. Keep the choice across tabs. Mark fixed annual panels in a mixed quarterly view. Where nothing switches, replace the control with the actual basis, such as Annual only, Periods as filed or Reported trades. Restore the choice on return. A search result available only annually may select Annual explicitly. Latest quarter always names both quarters.

### Table previews

Choose Trend rows by meaning, even when the company changes their order or wording. Preserve the filed labels and sign. Keep an unavailable figure visibly missing. All data retains all rows. For the as-presented statements, use the subtotals and totals actually filed. For example, NIKE’s page uses these rows in this order.

| Panel | Trend rows |
| --- | --- |
| Income statement | Revenue, gross profit, operating income, net income, diluted earnings per share |
| Balance sheet | Cash and cash equivalents, total current assets, total debt, total liabilities, shareholders’ equity |
| Cash flow | Cash flow from operations, capital expenditures, free cash flow, share repurchases, dividends paid |
| Quarterly results | Revenue, gross margin, operating margin, net income, diluted earnings per share, free cash flow |
| Latest quarter | Revenue, gross margin, operating income, net income, diluted earnings per share, cash flow from operations, free cash flow |
| Returns and leverage | Return on invested capital, return on equity, EBITDA, net debt to EBITDA, interest cover (EBITDA to interest expense), free cash flow conversion |
| Where the cash went | Free cash flow, share repurchases, dividends paid, debt repaid, debt issued |
| Income statement as presented | Revenues, gross profit, total selling and administrative expense, income before income taxes, net income, diluted earnings per share |
| Balance sheet as presented | Cash and equivalents, total current assets, total assets, total current liabilities, long-term debt, total shareholders’ equity, total liabilities and shareholders’ equity |
| Cash flow as presented | Net income, net cash from operations, investing and financing, exchange-rate effect, net change in cash |
| Per share | Diluted earnings, free cash flow and book value per diluted share, then diluted shares |
| Compound annual growth | Revenue, operating income, net income, earnings per diluted share and free cash flow |

### Sales mix

At Trend pair each available breakdown’s stacked annual bars with a compact table. Through 1090px stack the table below the chart. Show one bar even with only one year. Stack negative members below zero. Keep the existing legend, range and inspection controls. Use the same swatch for a member in the legend, chart and table.

Give every member one row with its latest amount, share of total revenue and reported growth under a named heading such as “vs FY2025”. Keep the latest table independent of chart filtering. Where only the latest year is plotted, show its reported comparison when supplied. All data adds the complete historical amounts, shares and growth rows. For a missing breakdown show its gap in place of the chart.

## Chart

Use Recharts lines, grouped or stacked bars and bars with a line. Keep series colours and order stable. Use latest variants for final bars. Put time left to right with legible period labels, dashed guides, a visible zero for signed bars and outlined lines. Leave gaps for unavailable observations. Only a measured zero sits at zero. Show — for unavailable and “not reported” for an absent line. Thin mark labels before they collide, keeping the latest period visible. For assumption tracking, use round actual points and an amber diamond only where an assumption exists.

Use unboxed legend buttons with a square for bars or a stroke for lines, name and unit. Expose pressed state. Strike through inactive entries and empty their swatches. Keep one series enabled. Offer Show all only while a series is off. Remove an unused axis and fit the remaining scales to visible observations in the chosen range. Put a sole axis on the left. With two units put the second on the right.

Centre one unboxed date range below the plot. Its 48px target opens a labelled dialog with trailing 1, 3, 5 and 10 year choices where available and All. A preset applies immediately. Native From and To selectors allow an inclusive custom interval, including one period. Keep the endpoints ordered. Apply commits, Cancel or Escape discards. Return focus to the range. Start with up to five years. A year is four quarters in Quarterly.

Hover, tap or focus the plot for the period and exact visible values. Support arrows, Home and End with spoken values. Larger view opens the same chart in a dialog with shared settings and a Close button. Return focus on close. Remember range and series per panel and frequency until reload. Zoom uses only the range control. A horizontal drag changes detail on the page. Vertical gestures scroll.

## Panel chrome

Use a rounded panel, compact title row, explanation and any judgment or tracking marker. Keep Glance figures and footers aligned. Trend lets the plot or table lead without repeating Overview’s headline. Divide the footer from the body. Keep the title during loading (◷), failed to load (×), not available for this company (∅) and nothing to show (○). Replace the body with that word and symbol. Leave other panels usable.

## Detail levels

Use a labelled native range from 0 to 2 with step 1. Show the selected name and expose it as value text. Tap the track, drag the thumb or use arrow keys. Commit on release and keep focus and the panel top in view. At All data pin the footer to the visible bottom within its panel, allowing for the phone safe area.

A primary drag on the plot advances one level to the right or retreats one to the left only when horizontal displacement exceeds 40 CSS pixels and 1.5 times absolute vertical displacement. Clamp at the endpoints. Cancel on pointer cancellation. Only Arrange handles move panels.

Glance gives the primary figure, comparison and miniature bars for up to five observations. Without a headline, show the lead row. Trend adds the labelled chart or key rows. All data keeps a chart where present and adds exact rows, including supporting figures. For service tables show every row. Use a labelled, focusable native table region with sticky row headings and units. Scroll the table horizontally within the panel.

## Grid

Use 12 columns, a 16px gutter and an 8px row unit. Round content height up to the next unit. Grow each row to its tallest panel. Respect owner order. Glance uses three columns, ordinary Trend six, tables and All data twelve. Start the four Overview measures at Glance and the rest at Trend. Give the main Overview trend eight columns beside four for the latest quarter. Cash spent uses a full row. Give a lone chart room to fill its row.

At 671–1090 use six columns for Glance and twelve otherwise. Through 670 use a 12px gutter and one column except for the four compact Overview Glances in two rows of two. In the default phone layout show the latest quarter before the main chart. An explicit owner order takes precedence. Keep each panel’s own level when its tab or position changes.

## Judgment markers

Place a statement marker by its table title, a line marker with the row label, a panel marker in the title bar and a KPI marker beside its figure heading. Press the marker for a popover with the reason, period and evidence. Escape or an outside tap closes it.

List all nine standard judgments by name on Company and Research. Show the level on the same row, wrapping at narrow widths. A company row opens the matching reason on Research. There, Enter or Space expands the reason and sources in place. Escape closes it. Use ○ Missing in the info style when no judgment exists and omit the disclosure.

## Levels and statuses

Pair word and symbol even in greyscale. Fine uses the positive surface, watch caution, concern negative and info neutral.

| Applies to | Word and cue | Foreground |
| --- | --- | --- |
| Judgment | ✓ Fine | `--color-fine` |
| Judgment | Triangle with ! Watch | `--color-watch` |
| Judgment | Diamond with ! Concern | `--color-concern` |
| Tracking | ↑ Ahead, ✓ On track | `--color-fine` |
| Tracking | ↓ Behind | `--color-concern` |
| Tracking | ∅ No data | `--color-info` |
| Line | ✓ Resolved | `--color-fine` |
| Line | = Computed, ∅ Not reported, ↗ Projected | `--color-info` |
| Line | ? Unmapped | `--color-watch` |
| Line | ≠ Mismatch | `--color-concern` |
| Older period | ↻ Needs renewal | `--color-watch` |
| Step | ◷ Waiting, ▶ Running | `--color-info` |
| Run or reply | ◷ Waiting, ▶ Working | `--color-info` |
| Step, run or reply | ✓ Done | `--color-fine` |
| Step, run or reply | × Failed | `--color-concern` |
| Run or reply | ■ Cancelled, ⊣ Budget reached | `--color-watch` |

## Run progress

Keep the working run expanded with its estimated spend, token count, step list and Stop run. Collapse history by default. Keep the outcome on each summary. Use equal padding above and below a closed summary. Add the gap below the summary only when open. Separate the meter and any controls from the next divider. Expand for the reason and failed step. A dot beside Runs stays visible on other pages during work.

## Research

End Overview with links to each report and its state alongside the nine financial judgments and their levels. Stack them through 1090px. Keep the prose on Research. Use one direct link to the eight earnings calls on Research. Follow with the latest questions, their states, All questions and the new question box. Keep these sections outside Arrange. At the top of Peers, show linked tickers with Remove and a ticker field with Add peer. Reflect membership in all three comparison tables. Keep Overview and Peers available for those controls even if every movable panel leaves them.

Research in the main navigation opens the reading page for the current company. Keep Questions, Research again and Judge again at the top.

Use a centred page up to 1120 wide with a 320 contents column, a 20 gap and a reading column. Keep contents beside the articles and pin it only when the viewport is taller than 1090. Through 1090 centre the page at up to 720 and collapse Contents into a native jump list above the text. Without scripts it starts expanded. Group calls by fiscal quarter, newest first. Link back to Contents after each report with text. Keep unwritten calls to one row where space permits.

The display order also changes. Keep the catalogue key `competitive_position`, but move “Competitive position” from fifth to third and call it “What protects the business (moat)”. It follows “The business in simple words” in both lists and in the text. Preserve the relative order of the other sections.

Show the title, period and state together. ✓ Passed uses fine and shows the full text with muted bracketed sources. × Withheld uses concern and shows “Written, but withheld: n findings” and the findings alone. ○ Not written uses info and has no body. Keep ↻ Needs renewal and its original period beside the state and offer Confirm unchanged on that section.

Set prose at heading size, line height 1.65 and a maximum of 65 characters per line. Allow paragraphs, emphasis, lists and quotes. Keep headings and tables outside the prose. A panel reference occupies a line of its own between paragraphs. Show the company panel at Glance with its period and a link to the original panel, as in Capital allocation.

## Thread

Keep one question history per company. Company shows the latest questions with their states, a new question box and All questions. Each latest question opens its own group on Questions. Research also links there. Asking leaves reports unchanged.

A message may belong to an earlier question. Store the original question’s identifier with each follow-up, including a follow-up to another follow-up. Give the reply writer that question and its group of earlier exchanges in order, even when other questions have intervened. The company’s latest exchanges alone are insufficient.

Centre the history at reading width and use the full column on phones. “Ask a new question about NIKE” and “Send” start a group. Link back to this box below the history. Filter question and answer text across all entries. Open matching groups in place and restore the previous disclosures when the filter clears.

Order groups by newest activity first. Show the original question, latest activity date, follow-up count when nonzero and the newest entry’s state. Wrap the state on narrow screens. Click, tap or press Enter or Space on the summary to expand. Show the original answer, then all follow-ups in the order asked, one level deep. Give each entry its date, state, answer with sources or run outcome, and View run when available. Escape closes the group and focuses its summary.

End every answered group, however old, with “Ask a follow-up to this question” and “Send follow-up”. Name each field by that label and its question, so that no two names match. Keep the field after a partial answer. Offer “Send again” on the affected entry for Failed, Cancelled and Budget reached. A retry keeps its place in the group. Done shows the answer. Working shows progress.

On send, clear only the submitted draft and clear the filter. Move the group to the top, keep it open and focus the submitted follow-up heading, or the summary for a new question. Announce Working. Allow one reply at a time per company. Until it finishes, disable all sends and retries on both pages, keep drafts editable and show “A reply is in progress. Your draft will stay here.” beside each disabled control. Announce completion and restore controls without moving focus.

## Explain control

On Company, place a 48px ⓘ button beside the figure or panel name. Give it the accessible name “Explain” followed by the target. Open a named dialog with the definition and a worked example when available. Close or Escape returns focus to the button.

## Renewal mark

Use ↻ Needs renewal with the fiscal period the item rests on. Keep it on the section summary, the judgment detail and its panel footer or row, and in the home row with the affected item. Never substitute the latest period.

## Quarter update

Group the gap marker and queue message at the start of the compact banner. Keep Refresh and Quarter update together on the right, wrapping the pair below the message on phones. Show the selectable work and estimated dollar limit before Start update. Show that same run with a progress bar, amount used, budget and step states after starting.

## Layout templates

In Arrange, keep the chooser below hidden panels. Default the scope to This company. The template affects every company using it. Offer Save this page as a template. The management page lists templates and exposes create, rename, delete and Make default.

## Arranging

Use the same draft and Done action for tab, order, title, visibility and level. Each panel belongs to one tab. Arrange starts on the current tab. The tab chooser includes empty destinations. Handles and arrows move within the tab. Move to tab appends the selected panel to the destination and follows it there. Hiding keeps its tab. Restore appends to that tab. Omit tabs without panels or fixed content on the company page. Apply the same rules to a template.

Show panels as labelled rows. Keep Reset and Done at the top. Highlight the picked row with a violet edge and raised surface and the destination with a dashed outline. Drag the handle with a mouse. On touch hold for 260ms first. Moving vertically more than 5px before then gives scrolling priority. Drop at the row under the moving centre. Escape cancels a drag.

Use the handle and arrow keys or the up and down buttons. Disable moves beyond the ends. Keep focus on the moved control or its handle. Announce “Revenue, position 2 of 11” with the actual name and counts. Use the selected row’s title field and detail slider to rename and resize. Restore hidden panels below. Done saves the draft and returns to the selected tab. Reset restores the default layout and announces the reset.

## Pages

| Page | Desktop | Phone |
| --- | --- | --- |
| Companies | Favourites, filters, status, revenue and open search | Wrap each row below identity |
| Company | Seven subject tabs and cross-tab figure search | Two rows of tabs and search, compact Overview |
| Research | Contents beside open reports and calls, then judgment reasons | Jump list above the text |
| Questions | Ask, filter and reopen dated replies | Single column with wrapping states |
| Arrange | One tab’s rows and selected editor | Wrap titles, keep arrows visible |
| Templates | Editor per template | Wrap actions |
| Quarter update | Checklist and working example | Stack budget and steps |
| Runs | Working and previous runs | Expand in place |
| Usage | Filtered runs and totals by company and kind | Scroll each table separately |
| Projection | Three equal headline returns, case selector, indented five-year tree excerpt and tracking | Keep the three returns together above the scrolling table |
| Projections | Return and status counts by company | Wrap filters above scrolling table |
