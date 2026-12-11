# 64U Manager UI Standard

The project owner controls the visual standard. These requirements apply to every current and future internal page.

## Shared styling

- [theme.css](Development/Native-HTTP-Shortcut-Review/Development/theme.css) is the single source for shared visual styling. Its documented variables define the approved palette, typography, dimensions, and spacing.
- Use the existing shared layouts and components, including `.ui-page`, `.section-title`, `.ui-panel-grid`, `.drive-card`, `.settings-panel-heading`, and the shared button, field, and file-list classes.
- Page styles may arrange components and implement functional layout constraints. Use the shared theme for appearance and avoid duplicate declarations, page-specific visual overrides, and inline styling that circumvents the theme.
- Editable text and numeric fields use the page accent on the outer border while hovered. Restore the normal border on pointer exit unless keyboard focus is active. Disabled and read-only fields keep their normal border.
- Use the shared `.state-switch` for ON/OFF controls. The entire 76 × 24 CSS pixel pill is clickable and contains a 16px slider. Use centered, bold 12px state labels with clearance from the slider.
- Center button labels on one line. Allow the complete label and horizontal padding to determine the minimum width, while using the approved height and font.
- Preserve unrelated interface elements when implementing functional changes.

## Page structure

- Use one full-width header per internal page, with an icon, a white page title, and any applicable page-wide actions.
- Keep descriptive text out of page headers. Put useful explanations in the relevant panel.
- Put panel-specific actions in their panel. Use the assigned page accent for panel titles.
- Use the shared panel spacing, padding, borders, and typography. Keep the Drives reference gaps defined in `theme.css`.
- Major screen panels and popup dialogs use a **3 CSS pixel solid medium-gray outer border** (`#707070`), defined by `--ui-major-border` in `theme.css`. Preserve their existing corner radii, dimensions, alignment, and spacing. Page headers, internal subpanels, dividers, buttons, and selection pills retain their existing borders and accents.

## Navigation and page accents

- Order the sidebar as shown below, with a subdued gray rule between each group and no visible group headings. Use these colors for nav labels and icons, active borders, page icons and panel titles, and control hover highlights.

| Group order | Navigation order and accents |
| --- | --- |
| 1 | Dashboard `#56AC4D` (Green), File Manager `#E5A04B` (Amber), Drives `#D4C34F` |
| 2 | Settings `#83C76A` |
| 3 | Print Manager `#B58ACD`, Information `#91A4DF` |
| 4 | BASIC Workshop `#E5A04B`, Help `#91A4DF` (Soft Blue) |

- The File Manager divider below the directory path follows the current File Manager screen accent through `--page-accent`. The other File Manager dividers and outer border use their shared neutral colors.
- Use the shared single-line directory breadcrumb with a bold “Path:” label and borderless parent links in the active page accent, neutral gray slashes, and a bold white current directory. In File Manager, use the shared blue breadcrumb link color for clickable parents and white for slashes. Keep it left-aligned and let long paths scroll horizontally. Keep source paths read-only when navigation would change an active selection or operation.
- Command Interface is part of Cartridge & Expansion. Open Drive A/B Options and IEC Diagnostics from their respective Drives cards using the same modal layout. Display C64U Model in Settings System Information as a read-only value. Open Settings with no category selected. Open the selected panel in a modal over the category grid. Center Settings overlays horizontally within the main content area. Position the top edge at one-third of the vertical space left after sizing the overlay. Fit the panel to its contents up to the viewport limit, then scroll internally when needed. Use a single standard action button labeled Close in the upper-right corner of every panel overlay. The top and right insets both use the shared inline panel padding. Keep the Close button fixed outside the scrollable content. Clear the category selection on dismiss or when leaving Settings. Follow the Settings overlay reference for header alignment and use multiple control columns where they fit.
- Omit unqualified or unsupported settings from Settings controls. A qualified control may be temporarily disabled when a valid functional dependency is unmet.
- Help presents the offline 64U Manager User Manual with the shared page accent, panel headers and controls. Keep Search Manual, Expand All and Collapse All together. Reserve a separate column for table-of-contents numbers and allow long titles to wrap.
- Settings → Screen Colors uses the existing page accents as factory defaults. Use the shared filled color control with contrasting text for All Screens, then a divider followed by Dashboard, File Manager, Drives, Settings, Print Manager, BASIC Workshop, Help, and About. Apply colors only to the page accent. Keep base text, surfaces, functional status colors, machine action colors, the logo, and BASIC Workshop’s editor colors independent.
- Keep Reset C64 `#D78045`, Reboot C64 `#E04444`, and the existing connection indicator anchored in the sidebar footer. Keep the Commodore logo and the BASIC Workshop screen and font palette independent of the page accents.
- Place the Open Native C64U Web Interface button on the Information page.

## Dashboard layout

Open Dashboard by default in the connected application and place it first in the sidebar. Dashboard uses its own Screen Colors preference and defaults to Green.

- Use a shared three-column, two-row panel grid directly beneath the Dashboard header at the desktop reference viewports. Put Joystick Input above Profiles on the left and Video Mode above Turbo Boost in the center. Keep those four cards equal in size and retain each quick control card’s Refresh button.
- Profiles displays the SD-backed profile selection, lock status, Restore Profile, and Manage Profiles. Manage Profiles opens the existing editor.
- Put Quick Actions in the right column spanning both rows. Align its top and bottom borders with the adjacent cards. Stack buttons vertically with shared gaps and center them horizontally. Use the Drives accent for Eject All Virtual Floppy Disks and reuse the existing confirmation and disk ejection workflow. Reset and Reboot remain in the sidebar.

## Settings category layout

Space category columns and rows 16px apart. Place the read-only System Information panel full-width below the category grid and its lower divider.

At the reference viewports and at 100% and 120% browser zoom, arrange the category buttons alphabetically down four equal-width columns of four. Keep the full labels on one line with shared button dimensions, spacing, and typography. The grid has no visible column headings or borders.

| Column 1 | Column 2 | Column 3 | Column 4 |
| --- | --- | --- | --- |
| 64U Manager Settings | Joystick & Controllers | Network Settings | SID Settings |
| Audio & Speaker Mixer | LED Lighting | Power Settings | Turbo Boost |
| Cartridge & Expansion | Machine Tweaks | RAM Expansion Unit | User Interface |
| Data Streams | Modem Settings | ROM Selection | Video Settings |

SID Settings places four equal bordered device subpanels above two equal addressing subpanels and a full-width SID Player & Mirroring subpanel. The three bottom switches sit on one row at the reference viewports. Save applies changed SID values for the current session.

Audio & Speaker Mixer places the two native mixers in bordered subpanels with matching source rows and aligned Volume and Pan headings. Save writes only changed mixer categories that support flash persistence. The footer states the current save scope.

64U Manager Settings stacks the Connection and Screen Colors subpanels under one header. Connect and Restore Default Colors stay with their respective subpanels. Color preferences apply immediately and save independently of connection settings.

LED Lighting places LED Strip Lighting and Keyboard Lighting side by side in equal-width bordered subpanels with matching control rows. Power LED Outputs use a full-width bordered subpanel below both lighting panels, with two equal-width pills aligned to the controls above. Save writes changed lighting categories that support flash persistence. Power LED outputs apply to the current session.

## CFG category menu

Arrange the 12 category buttons alphabetically down two equal columns of six. Read down the left column before moving to the right.

| Left column | Right column |
| --- | --- |
| Audio & Speaker Mixer | Printer Settings |
| Floppy Drive Settings | RAM Expansion Unit |
| Joystick & Controllers | ROM Selection |
| LED Lighting | Turbo Boost |
| Machine Tweaks | UltiSID & SID Addressing |
| Map Ultimate Audio | Video Settings |

## Profiles editor

- Open the shared Profiles editor from **Profiles** in Settings or **Manage Profiles** on Dashboard. Show the shared centered “Loading Profiles” activity while preparing the editor and dismiss it when the full editor opens or an error is shown. Open at the full 650px desktop width and keep the window dimensions fixed while it is open. Scroll the editor content when needed.
- Use the Settings accent, the shared popup header and footer, and the CFG editor’s two-column category grid. Keep the CFG categories in their corresponding positions. Place IEC Diagnostics and Power Settings below the left column, and SID Player and User Interface below the right column.
- Place the title on the left and the actions **Restore Profile**, **Save Profile**, **Actions**, and **Close** in that order on the right. Place the profile selector and lock-state button immediately beneath the header divider. Display **Locked** in green and **Unlocked** in amber, with centered white text, no icon, fixed 112 × 29 CSS pixel dimensions, and the standard white hover border. Toggling the lock updates the current editor in place.
- Put Create Profile, Import Profile, Rename, Duplicate, Export, and Delete in Actions, subject to the selected profile’s lock state. Create and Duplicate share the same single-line name field and equal-width footer actions. Locked profiles remain viewable, restorable, duplicable, and exportable.
- Keep category edits staged until Save Profile. Warn before discarding unsaved edits. Retain **Use Current Setting** for individual controls and use the footer “Only selected settings are restored when applying this profile.” Use the shared “Restoring Profile” activity during hardware application and verification.

## Settings overlay reference

- Compact CFG category popups fit their contents. At the reference viewports, the footer reads “Only selected overrides are saved in the CFG file.” on one line with at least `3ch` of clearance on each side. Allow additional width for the header or controls when needed. Keep single-column selection pills full width between the standard panel insets.
- The separator directly beneath each popup header uses the active screen’s accent through `--ui-popup-header-divider` and `--page-accent`. Settings follows the Settings screen color, and CFG Editor and File Manager popups follow the File Manager screen color. Screen Colors changes update the separator automatically. The outer popup border, footer dividers, and internal subpanel borders retain their neutral styling.
- Use the finalized V1.0.7 ROM Selection panel as the visual reference for all Settings overlays. Preserve its shared typography, panel insets, control padding, and spacing between headers, actions, and fields. Let each overlay size to its contents within the shared viewport limits.
- Action buttons and combined label-and-value controls have a **29 CSS pixel outer height, including borders**. Use the shared `--ui-control-height` through `--ui-button-height` and `--ui-field-height`, with border-box sizing. Use the shared 2px control border and `--ui-pill-radius`. Preserve the approved font sizes, weights, and horizontal padding for each control type.
- Vertically center button text, field labels, values, and dropdown arrows. Keep combined fields on one line in three columns. Left-align labels in a column sized to the widest label in the group, excluding punctuation. Put one colon in a shared separator column at the end of the label column. Left-align values one half-em (about two spaces) after the colon. Share the label and separator positions across matching side-by-side subpanels. Keep dropdown arrows and numeric spinners at the far right.
- Use equal-width columns and matching left and right panel insets for paired controls. Apply `.ui-overlay-control-columns` to set the gap between adjacent pills to the outer panel inset. Where a center divider is present, add `.ui-overlay-control-columns--divided` to leave one full inset of clearance on each side of the divider stroke.
- Network Settings places Network Identity across the top, Ethernet and Wi-Fi in the middle row, and Network Services and Time Synchronization in the bottom row. Use shared bordered subpanels with equal dimensions within each paired row. Keep 64U Manager Connection separate.
- In combined pills with an ON/OFF switch, match the REU Status control. Keep the label left-aligned and the switch vertically centered with a 1 CSS pixel gap between its right edge and the inside edge of the pill border. Use the shared 76 × 24px switch inside the 29px outer pill.
- Use ON/OFF switches for qualified binary enable/disable settings. Map ON to Enabled and OFF to Disabled. Apply and verify each change immediately through the setting’s qualified handler.
- Use the shared `.ui-dialog-panel-header` for every Settings overlay. Left-align the title in the standard panel-title font size and weight. Right-align actions on the same vertically centered row. Keep Close at the far right and place Refresh immediately to its left wherever Refresh applies. Refresh and Close use identical 29px action buttons. The header uses shared panel padding, a consistent height, and the full-width panel divider used by ROM Selection. Keep the header and Close above the scrollable content. Size the overlay so the full title, action widths, button gaps, and outer insets fit together. When the main content area limits that width, use the shared wrapping header for a long title and retain the standard button sizes, gaps, and insets. ROM Selection Refresh reloads both ROM sets and the available ROM lists. Each ROM Set header places Save and the activation action on the right, with corresponding controls sized and aligned identically across the two panels.
- Use full-color pills for color selectors, with the selected color filling the background. Choose black or white text by contrast and update the pill as soon as a selection changes. Reuse the Screen Colors contrast treatment and preserve the standard control height, border and spacing.
- Use `.ui-level-select` for mixer dropdowns with Emerald Green (#168C45) behind the light value text. Keep the centered value, standard arrow inset and 29px outer height. The native select has a transparent surface so the shared pill fill remains visible. Volume fills from the far left in Audio Mixer and Speaker Mixer. Calculate relative amplitude as `10^((dB - maximum dB) / 20)` using the highest native gain for that control. OFF is unfilled. Enforce a 2px minimum for non-OFF values. With a native maximum of +6 dB, −42 dB shows the minimum, 0 dB fills about half, and +6 dB fills the entire pill. Pan Center uses a 2px emerald line at the exact midpoint. Left and Right extend outward from that midpoint according to the native pan positions. Update the fill while editing and keep the existing Save behavior.
- Verify rendered outer heights, borders, radii, text alignment, and header spacing in Firefox at 100% and 120% zoom. Use the combined pills in ROM Selection as the height reference.

## Panel content spacing

- Use 14px of vertical panel padding and the existing horizontal padding. Leave 12px between the panel heading and the first content row.
- Use 6px between labels and controls and 10px between control rows. Use `.ui-panel-content` to stack content rows.
- Use 8px between buttons horizontally and 12px between them vertically. Standard buttons and input fields are 29px high.
- Let panels fit their contents. Use layout gaps for spacing and omit empty rows, spacers, and fixed heights unless the content needs a sized area, such as a scrollable list or editor.

## Equal-height panel grids

- Use `.ui-panel-grid--equal-height` with `.ui-panel-grid` when comparable panels need matching dimensions, as on Drives. The variant uses equal-height rows and stretches each grid item to its row.
- Align comparable controls in the same internal row, including when a panel has no optional content. Ordinary settings panels continue to fit their contents.

## Approved Drives baseline

The Drives layout is frozen. Changes to its appearance, dimensions, spacing, alignment, controls, or scrolling require explicit approval from the project owner. Update the references and compliance expectations only for an approved layout change.

| Firefox zoom | Content viewport | Each of the eight panels | Title row | Drive Number control relative to the card |
| --- | --- | --- | --- | --- |
| 100% | 1500 × 864 | 597 × 162.77 | 34 | Left 43.35, top 117.77, width 112.03 |
| 120% | 1250 × 720 | 478 × 153.43 | 26 | Left 37.10, top 108.77, width 88.15 |

All measurements are in CSS pixels. The reference window is 1500 × 950 in Firefox headless. The captures use read-only test data showing a mounted floppy, an empty floppy drive, a Virtual Hard Drive mapped to the RAM disk, and five unassigned slots.

- Use two equal columns and four equal rows, including unassigned slots. Keep 8px gaps between panels and 10px below the page header.
- Keep the 10px radius and the shared 3px outer border. Paint the panel frame inward so the original sizing and content alignment are preserved. Firefox rounds painted strokes at non-integer zoom.
- Leave 10px between the title row and the mounted-storage indicator. Floppy indicators are 26px high, with about 14px below at 100% and 13.33px at 120%. The partition indicator is about 30px high with 10px below.
- Keep each Drive Number pill in the same position and display the number inside it as “Drive 8”, “Drive 9”, and so on. Align Drive Type, Load, Eject, and Save Partitions with the bottom of the 29px Drive Number field. The bottom inset is 16px at 100% and about 15.67px at 120%.
- Use the standard 29px height for Drives controls and switches. Keep Drives switches 76px wide with proportionally scaled sliders (about 19.3px), 1px inline slider clearance inside the border, and bold 12px labels. Center switches vertically in the title row. Keep the partition selector and its actions on one line.
- All eight panels fit without vertical scrolling at both reference viewport sizes. Retain normal scroll behavior for smaller windows.

Reference screenshots are available at [100%](Development/Native-HTTP-Shortcut-Review/screenshots/ui-baseline/drives-100.png) and [120%](Development/Native-HTTP-Shortcut-Review/screenshots/ui-baseline/drives-120.png).

## Instructional text

- Keep instructions throughout the application short, clear, and practical. Include technical details only when users need them to act or make a decision. Avoid repeating information already shown nearby.

## BASIC Workshop editor

- Use the bundled CC0 BESCII Mono with equal font size and line height. The centered text area holds 40 × 25 square cells at a 1.6:1 ratio. At the reference viewports, use 21px cells (840 × 525 CSS pixels) at 100% and 15px cells (600 × 375 CSS pixels) at 120%. The vertical scrollbar, when needed, sits outside the text area.
- Use a square Dark Gray `#4A4A4A` frame 8px wide and 8px of matching internal padding on each side of the text area. Keep the outer panel rounded. Match the Drives page insets, center the screen vertically above the footer, and use equal horizontal gaps from panel edges to controls and from controls to the frame. The Workshop fits without a page scrollbar at both reference viewports.
- Default to Colodore Blue `#2E2C9B` for the BASIC screen and Light Gray `#B2B2B2` for text. Use white `#FFFFFF` for the caret. Selected text uses dark blue `#172452` on light gray `#D8D8D8`. Keep the editor opaque and apply the palette inside the screen only.
- Wrap visually at 40 columns without adding line breaks to BASIC source. Scroll vertically only when the program exceeds 25 visual rows. The editor has no horizontal scrolling.
- Stack Screen Controls, Program Controls, and File Controls in that order in the left column. Keep the Special Characters palette visible in a compact two-column grid on the right. Its buttons use the selected screen and text colors and insert the full token at the cursor. Use equal-width columns, shared control dimensions and gaps, and distribute the groups through the available panel height without resizing the buttons. Adapt the square cell size to keep both columns beside the screen at the reference viewports. On smaller windows, place the columns below the screen. Keep the filename and program status in the shared panel footer.
- Use `.ui-side-section-heading` to center side control headings in the page accent. Keep Screen and Font side by side with the selected color as each button’s fill and contrasting black or white text.
- The shared switch sits below the Screen and Font buttons, with its Uppercase label on the left. It defaults to ON. ON types uppercase on unshifted letter keys and the native PETSCII graphic on Shift+letter. OFF types lowercase on unshifted keys and uppercase on Shift+letter. Save the input mode in browser storage. The switch and C=+Shift both immediately redraw the entire editor in the selected character set. Font substitutions change the displayed glyphs while leaving existing source, PRG bytes and square cell dimensions intact. The physical C64's active character set controls how those bytes appear there. [KERNAL keyboard tables](https://www.pagetable.com/docs/C64_KERNAL_03_LST.pdf#page=34)
- Inside the editor, Left Alt acts as Commodore (C=). C= plus a letter inserts the native alternate PETSCII graphic. C= plus Shift changes the keyboard mode. Keep the compact Keyboard Reference beneath Special Characters with a centered page-accent heading and standard body typography.
- Render both PETSCII graphic banks with dedicated square-cell BESCII glyphs. Preserve their native PRG bytes and continue accepting existing Unicode spellings in saved source or pasted text.
- Screen and Font share the Colodore palette in native VIC-II index order. The menu swatches and editor use the same RGB values. Hover or keyboard focus previews a choice. Selection commits it and saves it in the browser.

| Index | Color | RGB |
| --- | --- | --- |
| 0 | Black | `#000000` |
| 1 | White | `#FFFFFF` |
| 2 | Red | `#813338` |
| 3 | Cyan | `#75CEC8` |
| 4 | Purple | `#8E3C97` |
| 5 | Green | `#56AC4D` |
| 6 | Blue | `#2E2C9B` |
| 7 | Yellow | `#EDF171` |
| 8 | Orange | `#8E5029` |
| 9 | Brown | `#553800` |
| 10 | Light Red | `#C46C71` |
| 11 | Dark Gray | `#4A4A4A` |
| 12 | Medium Gray | `#7B7B7B` |
| 13 | Light Green | `#A9FF9F` |
| 14 | Light Blue | `#706DEB` |
| 15 | Light Gray | `#B2B2B2` |

## Multi-section panels

- Add `.ui-multi-section-panel` to the shared panel. Place its internal heading and actions in `.ui-multi-section-intro`. Use `.ui-multi-section-body` for each following section and `.ui-panel-footer` for optional instructions at the bottom.
- Separate the intro and sections with the same full-width divider. The theme controls its thickness and color.
- Use the shared panel padding above and below each section. Equivalent contents should render at equal heights. Preserve the standard control dimensions and alignment.

## Panel footers

- Use `.ui-panel-footer` for File Manager status and panel instructions. It defines the shared minimum height, vertical padding, muted text size, and full-width top divider.
- Use the ROM Selection footer as the Settings overlay reference. Apply `.ui-panel-footer` and `.ui-panel-footer--centered` to share its full-width top divider, font size, weight, text color, vertical padding, and horizontal and vertical centering. Include a footer only when the overlay needs instructional or explanatory text.

- For multiple centered footer instructions, use `.ui-panel-footer--stacked` and place each statement in its own paragraph. Center each line independently and use the shared footer spacing.

## Notifications

- Anchor activity and information boxes to the panel that initiated the operation and center them on both axes using the shared components. Center dialog activity within its dialog. Use the entire page as the anchor only for page-wide work.
- Page-level Refresh operations that show activity use the shared Refreshing pill, centered within the main content area. Use the standard button height and typography, the current page accent, and dismiss the pill when the refresh completes.
- Retrieve current settings silently when a panel opens or refreshes. Show activity and success popups only for operations that change state. Continue to report read and write errors.
- Show temporary success and confirmation messages for 2 seconds using the shared `UI_CONFIRMATION_MS` timing constant. When an operation uses a progress popup, update that same popup to show the success confirmation for 2 seconds after completion. Refreshes must leave the confirmation visible until it expires. Keep persistent setting guidance in the relevant control or shared footer.

- Use `.ui-confirmation-popup` for success confirmations within a control section. Keep the soft amber popup centered, with 3px clearance on all sides and centered text. Use the shared control border, pill radius, padding, and typography. Position the popup over its section so it occupies no layout space.

## Changes and approval

- Reuse approved components for new features. If an existing component cannot meet a functional requirement, get the project owner's approval before adding a component or visual exception.
- Get the project owner's explicit approval before changing the visual standard or introducing new colors, font sizes, spacing, borders, padding, or control dimensions.
- Apply approved universal changes centrally in `theme.css`.

## Verification

Before completing a UI task, verify compliance with this document, confirm that shared styles come from `theme.css`, and check alignment and spacing in Firefox at 100% and 120% zoom. Check that unrelated pages retain their approved appearance and functionality. Both the implementation and the interface must meet the standard.

Run the permanent Firefox UI compliance check with `python3 -B Development/Native-HTTP-Shortcut-Review/tests/test_ui_compliance.py` from the workspace root. It checks button wrapping and text overflow as well as multi-section panel dividers, padding and section heights. On Drives it checks the frozen viewport, panel dimensions, spacing, control heights, alignment, switch dimensions, and absence of vertical scrolling. It also checks outer-border highlighting for editable fields. All checks run at both zoom levels.
