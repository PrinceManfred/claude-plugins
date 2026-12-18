---
name: sheet-music-scan
description: Turn phone photos or flatbed scans of sheet music into a clean, straightened, tightly cropped PDF sized for a tablet. Use when the user sends pictures of sheet music, a method book or a songbook and wants them cleaned up, cropped, split into pages or made into a PDF.
---

# Sheet music photos to a clean PDF

The scripts in `scripts/` do the image work. Your job is to pick each page's corners, run the scripts, look at every result, and fix anything that looks wrong.

## Defaults

- **Target screen:** 11-inch iPad (A16), portrait, aspect `1640:2360`. If the user names another device, pass its portrait screen ratio to `make_pdf.py --aspect`.
- **Grayscale** for pages that are only music. Use `--color` when the user wants to keep colored teaching boxes (method-book pages with pink, yellow or blue panels).
- **Remove the colored side tabs** (for example a yellow "Ranchera Valseada" thumb tab) so the music can be larger. Pass `--keep-tabs` if the user wants them kept.
- Keep the title, composer line, page number, every lyric line and the rehearsal marks.
- Only include the pages the user wants in the PDF. If they send test pages first and then "the actual song", the PDF holds only the song.

## Setup

```bash
pip install --break-system-packages opencv-python-headless numpy img2pdf
```

The `scripts/` folder is inside this skill's own folder, the base directory you were given when the skill loaded, not in your working folder. Run each script by that full path, for example `python3 -I "<skill base directory>/scripts/clean_page.py" ...`. Copy each photo into its own working folder, and give all file paths as arguments.

## Steps

1. **Read the corners.** Run `scripts/grid.py photo1.jpg photo2.jpg ...`. For each photo it writes `<name>_grid.jpg` (labelled every 100 px in the source's own pixels) and `<name>_corners.jpg` (each corner zoomed, with lines every 50 px from the tile's stated origin). Look at both and write down the page's four corners in source pixels, in the order **top-left, top-right, bottom-right, bottom-left**.
   - Use the corners of the page being read. Leave out the facing page, the stack of page edges at the side, and the table or cloth.
   - Where the page curls up near the spine, put the corner on the visible page edge. Text that ends up just outside the corners is still kept.
   - A photo of an open spread holds two pages. Pick corners for each page and run step 2 once per page.
   - For a flatbed scan that is already just the page, leave out `--corners`.
2. **Clean each page.**
   ```bash
   python3 -I scripts/clean_page.py photo.jpg page1.png --corners "x,y x,y x,y x,y" --spine right
   ```
   `--spine` is the side the binding is on. A left-hand (even) page has its spine on the right, and a right-hand (odd) page has it on the left. Use `none` for a loose sheet. The flat side is the side that stays fixed while the curve near the spine is straightened.

   The script:
   - corrects the perspective
   - tracks every staff line and straightens the curve near the spine
   - evens out the lighting while keeping pastel boxes their color
   - fades show-through from the back of the page to white
   - removes margin tabs, page-edge shadows and cloth or table edges
   - crops tightly with a 30 px margin
3. **Check every page.** Look at a downscaled copy of each output, and zoom in on the side by the spine. Check that:
   - every system is present
   - staves are straight
   - no dark band runs along an edge
   - chords and lyrics are intact
   - nothing is cut off at the edges

   If something is wrong, adjust the corners or the spine side and run the page again. The table below lists the usual fixes.
4. **Build the PDF.**
   ```bash
   python3 -I scripts/make_pdf.py "Song Title.pdf" page1.png page2.png --aspect 1640:2360
   ```
   This puts every page on the same canvas with the screen's shape, so pages fill the screen and line up when turned. Render the PDF (`pdftoppm -r 40 -png`) and look at it before you send it.
5. **Deliver.** Send the PDF. Tell the user in a line or two what was fixed and anything still imperfect, for example a slight dip in the last measure where the page curved most.

## When a result looks wrong

| Symptom | Fix |
| - | - |
| A whole system or the title is missing | A corner is too far in, or content touched the crop edge. Move that corner outward a little. |
| A staff line looks doubled or thick | Usually a bad corner skews the tracking. Re-check the corners. The script already removes duplicate line tracks. |
| A dark band along the top or a side | Move the corner off the shadow or cloth. Wide dark bands are removed, but a corner placed inside one keeps part of it. |
| Staves still bend near the spine | Make sure `--spine` names the side the binding is on. |
| Colored boxes came out white | Use `--color`. |

## Limits to tell the user about

- Blurred notes and glare can't be recovered, only made more readable.
- The script straightens vertical bending only. Measures right by the spine stay slightly narrow.
- The output is images, not editable notation (MusicXML).
- The best input is a flatbed at 300 dpi in grayscale, with the scanner's auto-enhance off, pressing the book gently near the spine. Next best is a photo taken straight down in even daylight on a dark surface.
