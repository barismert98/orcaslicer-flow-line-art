# Print a picture as one continuous line

*How-to guide · Flow Line Art 1.4.6 · OrcaSlicer 2.5*

Flow Line Art draws a picture on a printed base with a single unbroken line. The line gets wider where the picture is dark and thinner where it is light, so the picture appears without any color change inside it. This guide takes you from installing the plugin to your first print on a Bambu Lab X1 Carbon with an AMS.

**Contents:** [1. Install](#1-install-subscribe-and-activate) · [2. Find the tab and the setting](#2-where-the-tab-and-the-slicing-step-are) · [3. First print](#3-your-first-print-step-by-step) · [4. Key settings](#4-key-settings) · [5. Printing tips](#5-printing-tips-x1-carbon-ams-cool-plate-supertack) · [6. Troubleshooting](#6-troubleshooting)

## 1. Install, subscribe and activate

Flow Line Art runs inside OrcaSlicer 2.5 and needs nothing else installed.

1. Open OrcaSlicer and go to the home page (the house icon at the left of the tab bar).
2. Open **OrcaCloud** and sign in to your Orca Cloud account.
3. Find [Flow Line Art](https://cloud.orcaslicer.com/app/plugins/shared-plugins/363402d5-9018-4242-919f-a4341146d616) and press **Subscribe**.
4. Open the main menu (the **☰** icon next to **File**) and choose **Plugins**.
5. Press **Refresh**, find Flow Line Art in the list and tick its **Activate** box.
6. If the tab doesn't show up right away, restart OrcaSlicer.

![OrcaSlicer's main menu with Edit, View, Preferences, Open Speed Dial, Preset Bundle, Sync Presets, Plugins and Help](menu-plugins.png)

*The main menu. **Plugins** opens the Plugins dialog.*

![The top of the Plugins dialog: a search box, Refresh and Install plugin buttons, and the Activate, Name, Plugin Version, Source and Status columns](plugins-dialog.png)

*The top of the Plugins dialog. Tick **Activate** in Flow Line Art's row. The Permissions tab below the list shows what you've allowed the plugin to do.*

> [!NOTE]
> Flow Line Art adds two things: the **Flow Line Art** tab, where you design the picture, and a slicing step called **Flow Line Art G-code**, which draws the line when you slice. You'll use both.

## 2. Where the tab and the slicing step are

Once the plugin is active, **Flow Line Art** appears in the main tab bar, after Prepare, Preview, Device, Project and Calibration.

![OrcaSlicer's tab bar with the Flow Line Art tab selected after Calibration](tab-strip.png)

*The Flow Line Art tab in OrcaSlicer 2.5.2.*

### Turn on the slicing step

The picture is made when you slice. OrcaSlicer runs the plugin's slicing step only when the process preset asks for it, so do this once:

1. On the **Prepare** tab, open the process settings and click the **Others** tab.
2. Scroll down to **Slicing Pipeline Plugin** and press **Add plugin**.
3. Choose **Flow Line Art G-code** and press **OK**.
4. Save the process preset (the disk icon next to its name), for example as “0.20mm Standard – Flow Line Art”. Next time, just pick that preset.

![The Select slicing-pipeline Plugin dialog listing Flow Line Art G-code](plugin-picker.png)

*The plugin picker that **Add plugin** opens.*

![The Others tab of the process settings with Flow Line Art G-code listed under Slicing Pipeline Plugin](process-others.png)

*Process → Others after the pick. The orange arrow means the preset has unsaved changes.*

> [!NOTE]
> The setting can stay on for other prints. When the plate isn't a Flow Line Art base, the slicing step leaves the G-code as it is.

## 3. Your first print, step by step

### Step 1: Set up the printer, plate and two filaments

On the **Prepare** tab, choose the Bambu Lab X1 Carbon with the **0.4 mm** nozzle and the **0.20mm Standard** process. Set the plate type to **Cool Plate SuperTack** with the plate icon next to the printer.

Add a second filament so the base and the line each have their own. A light base with a dark line gives the strongest picture, for example white and black PLA. Click a filament's number to set its color: the tab draws its preview in these colors.

![The Printer and Filament panels: Bambu Lab X1 Carbon, 0.4 nozzle, filament 1 white PLA Basic and filament 2 black PLA Basic](printer-filaments.png)

*X1 Carbon, 0.4 mm nozzle, white PLA as filament 1 and black PLA as filament 2.*

### Step 2: Choose a picture and the filaments

Open the **Flow Line Art** tab and press **Choose a picture**. Drag the picture to move it inside the frame, and scroll to zoom. Then, under **Filaments**, set **Base** to the light filament and **Line** to the dark one.

Pictures with a clear subject and strong light and shadow work best. Fine texture is lost at line scale.

![The Flow Line Art tab with an orange spiral picture loaded, its preview as a black spiral line on white, the Before you slice checklist all green, and the line length, time, width and flow below](tab-picture.png)

*The plugin's own spiral icon as the picture, drawn as a 60 mm Spiral on a circle. The preview uses your filament colors. Below it the tab estimates the line length, its print time, the width range and the peak flow.*

### Step 3: Check the list

The **Before you slice** list on the right reads your printer, process and filament settings. All of its points should be green before you slice. If one isn't, its text says what to change.

### Step 4: Save the job and add the base

Press **Save job and add base to plate**. Flow Line Art saves your settings and the picture, and puts a plain base on the plate with each filament already assigned.

The first time, OrcaSlicer asks whether the plugin may read the base file it just made, and may ask about the Python `open` event too. Press **Yes** to both. Your answer is kept in the Plugins dialog's **Permissions** tab.

![Plugin permission request: Flow-Line-Art is requesting to read the following file, with Yes and No buttons](permission-read.png)

*Permission to read the base file (the file path is blurred here).*

![Plugin permission request: Flow-Line-Art is requesting permission for the Python audit event open, with Yes and No buttons](permission-open.png)

*Permission for the Python `open` event.*

The base arrives as a small project. If the process preset has unsaved changes, OrcaSlicer asks what to do with them. Press **Save** to keep the slicing step in your preset. If you press **Discard**, check that **Flow Line Art G-code** is still listed under Process → Others before you slice.

![The Load project: unsaved changes dialog listing Process settings, Others, Slicing Pipeline Plugin with the new value Flow Line Art G-code, and Discard and Save buttons](unsaved-changes.png)

*Save the process preset before pressing the save button and this question doesn't come up.*

![The Prepare tab with a round 60 by 60 by 1 mm base in the middle of a Cool Plate SuperTack and the prime tower at the back right](base-on-plate.png)

*The base on the plate: 60 × 60 × 1 mm for a 60 mm circle with 4 base layers and 1 line layer. It is plain until you slice. The prime tower sits at the back.*

> [!WARNING]
> If you change any setting in the tab later, press the save button again before slicing. The slice uses the last saved job.

### Step 5: Slice and check

Press **Slice plate**. On a Bambu Lab printer the preview shows the line on top of the base, and the G-code view marks the plugin's block with `; FLOW_LINE_ART_END`.

![The Preview tab zoomed on the disc: the spiral line covers the top, the filament table shows about 4.3 g and a total time of 14 minutes, and the G-code view shows the FLOW_LINE_ART_END marker](preview.png)

*The sliced example: 14 minutes and 4.3 g in total, with one filament change.*

Back in the Flow Line Art tab, press **Check last slice**. The **Last slice** box confirms what the slicing step did, or tells you why it left the G-code alone.

![The Last slice box: Replaced the top 1 layer(s) with a 4.1 m line from Z1, 2 min.](last-slice.png)

*The slicing step replaced the top layer with the line.*

### Step 6: Print

Press **Print plate**, map filament 1 and filament 2 to the AMS slots holding your base and line filaments, and send the job.

## 4. Key settings

### Style and shape

![The Style card with Spiral, Zigzag, Hilbert, Relief and Calibrate, and the shapes Square, Circle, Rect, Oval and Hex](settings-style.png)

*Styles on top, shapes below. Shapes a style can't fill are grayed out.*

**Spiral** runs from the center out with even spacing; it fits a circle, square or rectangle. **Zigzag** draws straight rows and fits every shape. **Hilbert** folds the line into a square maze and needs a square. **Relief** stacks extra passes where the picture is dark, so the picture also shows as depth in raking light. **Calibrate** prints a test disc with bands of tone steps, explained below.

![Spiral preview of the sample picture](style-spiral.png)

*Spiral*

![Zigzag preview of the sample picture](style-raster.png)

*Zigzag*

![Hilbert preview of the sample picture on a square](style-hilbert.png)

*Hilbert (square)*

![Relief preview of the sample picture](style-relief.png)

*Relief*

> [!WARNING]
> Relief is experimental: the stacked passes can print rough. Start with Spiral or Zigzag.

### Size and layers

![The Size and layers card: Art size 60 mm, Ring width 2 mm, Layer height 0.2 mm, Nozzle 0.4 mm, Base layers 4, Line layers 1, and the line Base 0.80 mm plus line 0.20 mm equals 1.00 mm](settings-size.png)

*The total height is shown under the fields.*

| Setting | What it does |
| --- | --- |
| Art size | The width of the picture. Rectangle and oval ask for a width and a height instead. |
| Ring width | A solid border of full-width line around the edge, which frames the picture. |
| Layer height, Nozzle | Must match your process and printer presets. The checklist tells you when they don't. |
| Base layers | How thick the plain base is. Four layers of 0.2 mm give a stiff 0.8 mm disc. |
| Line layers | How many times the line is retraced on top. One is enough for most pictures. |

### Line width, flow and speed

![The Line width, flow and speed card: Line pitch 0.65 mm, Min width 0.24 mm, Max width 0.64 mm, Flow multiplier 1, Print speed 40 mm/s, Width change limit 0.15](settings-line.png)

*The defaults suit a 0.4 mm nozzle.*

| Setting | What it does |
| --- | --- |
| Line pitch | The distance between neighboring turns or rows. Smaller shows finer detail and makes a longer line. |
| Min width, Max width | The line's width in the lightest and the darkest parts. A wider range gives more contrast. |
| Flow multiplier | Scales the line's extrusion only. Raise it a little if thin parts break up. |
| Print speed | The line prints at this constant speed; only the flow changes. |
| Width change limit | How fast the width may change along the line, in mm of width per mm of path. Lower is smoother, higher is sharper. |

### Tone

![The Tone card: Automatic tone ticked, Invert unticked, Contrast 1.20 and Gamma 1.00 with sliders](settings-tone.png)

*Tone controls work on the picture before the line is planned.*

**Automatic tone** stretches the picture over its own light-to-dark range, which helps dull photos. **Invert** swaps light and dark, for a light line on a dark base. **Contrast** and **Gamma** fine-tune the result; watch the preview as you move them.

**Calibrate** prints a test disc with bands of tone steps in your filaments, darkest first. Enter the step that looks mid-gray and press **Set gamma from it** to match the tab's tones to your print.

## 5. Printing tips: X1 Carbon, AMS, Cool Plate SuperTack

- **Plate.** Set the plate type to **Cool Plate SuperTack** in OrcaSlicer, so the bed temperature comes from the filament preset's SuperTack value. Keep the surface clean and free of grease; the thin base needs a flat, fully stuck first layer.
- **Prime tower.** Leave it on. The line is the only part in the second filament, and the tower cleans the nozzle after the swap, so the start of the line isn't a gray mix. The checklist warns when it's off.
- **AMS mapping.** In the **Print plate** dialog, check that filament 1 goes to the base color and filament 2 to the line color. A swapped mapping prints a white line on black.
- **One filament change.** The base prints first and the line last, so a plate needs only one change. The 60 mm example takes 14 minutes and about 4.3 g of PLA.
- **Matching presets.** Keep the tab's layer height and nozzle the same as the process and printer presets. Otherwise the slice stops with a message.
- **Removing the print.** Let the plate cool, then flex it. The disc is thin, so don't pry it off with a scraper while it's warm.
- **First picture.** Start with the defaults and a high-contrast picture. Print the **Calibrate** disc once per filament pair if the tones look off.

## 6. Troubleshooting

**The Flow Line Art tab doesn't appear.**
Open ☰ → Plugins, press Refresh and make sure Flow Line Art is ticked in the Activate column. Then restart OrcaSlicer. If you have both a downloaded copy and the subscribed one, activate only one: two copies can't run side by side.

**The slice shows a plain base, without the line.**
Check Process → Others → Slicing Pipeline Plugin lists Flow Line Art G-code, then press the tab's save button again and re-slice. **Check last slice** tells you what the slicing step did.

**The slice stops with a message about layer height or nozzle.**
The tab's Layer height and Nozzle must match the process and printer presets. Change them in the tab, save again and slice.

**OrcaSlicer asks for permissions or about unsaved changes when the base is added.**
Answer Yes to the permission requests: the plugin reads only the base file it just made. For unsaved changes, press Save, or save the process preset beforehand. See Step 4.

**The base isn't added to the plate.**
Adding the base automatically works on Windows. On other systems the tab shows where the base file is; import it with File → Import.

**Thin parts of the line break up, or dark parts blob.**
For gaps, raise Min width or the Flow multiplier slightly. For blobs, lower Max width or raise the Line pitch. Keep the peak flow under your filament's volumetric limit; the tab shows it below the preview.

**The picture looks flat, or light and dark are swapped.**
Turn on Automatic tone or raise Contrast. If the line is lighter than the base, tick Invert, or swap the Base and Line filaments.

**I print on another brand of printer.**
The slicer preview shows the plain base there, but the line is in the exported G-code. Export it and press Check last slice to confirm.

---

Flow Line Art 1.4.6, the current version on Orca Cloud. Screenshots are from OrcaSlicer 2.5.2 on Windows with a Bambu Lab X1 Carbon profile. The sample picture is the plugin's own spiral icon. Flow Line Art is free and open source under GPL-3.0-or-later.
