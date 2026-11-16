# Brief: "New Zealand — A Month of Currents" (cinematic edit, v3)

## What this is

A ~5-minute, 16:9, music-driven short film built from the particle-trail renderer in
`misc_scripts/animate_run_particles.py`. No narration. Text is scientific, not poetic: each chapter has a
short label (the feature's name) and a one- or two-line caption stating what the feature is and one number,
computed from the run wherever possible.

**The film is one continuous drone flight over the ocean surface.** There are no hard cuts between
chapters: the camera flies from one feature to the next, and the particle world keeps running underneath
it. This is the top priority of v3 and shapes the architecture (see *Continuous flight*). The only
exceptions are the dissolve into and out of the vertical cross-section (a different plane) and the ending.

v3 supersedes v2. Added: the continuous-flight architecture, the East Auckland Current follow shot with
the three permanent eddies (filtered fields, highlighted corridor), the "collision zone" mean-flow shot,
bottom-centre white captions.

## What already exists — reuse, don't rewrite

- `misc_scripts/animate_run_particles.py` — particle advection (`spawn`, `step`, `splat`, `composite`,
  `hourly_loader`, `fields_at`) and tuning constants. `composite()` uses the soft tone map
  (`trails = 1 - exp(-canvas)`), not a hard clip.
- `misc_scripts/animate_run_lic.py` — typography (serif title, monospace labels), `TEMP_CMAP`,
  `TEMP_RANGE`, `PLACES`.
- `misc_scripts/run_figs_common.py` — `REPO`, `RUN`, `load_grid()`.
- Data: `RUN` — hourly surface `u_eastward`, `v_northward`, `temp`, 745 hours (1 Jan – 1 Feb 2026) on the
  ROMS grid from `load_grid()` (~5 km; `mask_rho` for land). Do not assume Mercator or uniform spacing:
  place things through `lon_rho`/`lat_rho` and use `pm`/`pn` (sampled at the particle) for every m/s →
  cells conversion. The daily-averages file has 3-D `w`, `temp`, velocities and `zeta` — needed for the
  cross-section, the mean-flow shots and the caption numbers.
- `video/film/nz_currents_film.mp4` (3:10) is v1; keep for comparison.

Conventions to keep: the same SST colormap and 10–24 °C range everywhere (cross-section included),
brightness = speed, land black, monospace labels, serif title.

## Continuous flight — architecture

**One world, one clock, one camera.** The whole film is a single simulation: the particles live in model
coordinates over the full domain and the trail canvas rides with the camera at screen resolution (the
tightest zoom, Cook Strait at 2.8° width, needs 42 px/cell, so a fixed full-domain canvas would be 4 GB;
the camera-attached canvas is re-anchored by whole pixels as the camera moves and resampled only while
the zoom changes, so trails stay crisp during holds and tracks). Particles are seeded over
the whole domain at a density defined per world pixel. Model time advances monotonically through the film
at a rate that varies by chapter (see table), always sub-stepped at ≤ 1 h. The camera is a single spline
through all keyframes of all chapters (`t_seconds, lon, lat, view_width_deg`), Catmull-Rom in position and
log-zoom, so there is never a seam.

**Flights between chapters are "crane up, fly, crane down".** 4–8 s each. Zoom out by 1.5–2.5× during the
first third, travel, zoom back in during the last third, with ease-in/out at both ends. Apparent motion on
screen stays ≤ 4 px/frame during flights and ≤ 0.8 px/frame during holds and tracks. The viewer should
always see where they are going; a flight that never climbs reads as a slide, not a drone.

**View transform.** For each screen pixel compute the world position from the camera state and sample the
world canvas bilinearly at fractional coordinates (`map_coordinates`); block-average before sampling when
pulled back > 2×. Integer crops judder — never crop.

**Field switching.** Some chapters advect particles with filtered fields (4-day running mean, 31-day mean)
instead of hourly ones. Switch by blending the two velocity fields linearly over 3 s of film time so the
particles never jump. Field in use is noted in the table.

**Landscape, full-frame, always.** Every frame of the film is the ocean filling the whole 16:9 picture,
the way the Cook Strait cold open already is. No pillarboxing, no side panels, at any point. The domain is
portrait, so a "wide" view is a landscape crop spanning the domain's full width (~9° of latitude tall);
the whole domain is shown by *tilting* the camera north→south over the chapter, not by zooming out into
black bars. Nothing in the picture is ever black except land.

**Text.** All text lives inside the lower 15 % of the frame. Captions are white monospace, bottom-centre:
label line (~22 px at 1080p) over one or two caption lines (~18 px), fading in over 12 frames once the
camera has settled on a chapter and out before the flight leaves. The date and a thin progress bar sit
bottom-left (~16 px, bar 3 px tall); the colour key (short bar + "10 °C" / "24 °C" / "brightness = speed")
sits bottom-right, small, and only during chapters 2 and 9. The title appears once, in the cold open, as a
bottom-centre caption at the same size as the chapter labels, and never again. Nothing ever in the upper
85 % of the picture. Place labels (`PLACES`) fade in only when in frame and never overlap a caption.

**Captions compute their numbers.** Every `{x}` is evaluated from the run at render time and logged to
`video/film/caption_numbers.json`. Textbook figures are marked *fixed*. Exaggerations are disclosed.

## The East Auckland Current follow shot (chapter 4) — specification

The drone follows the mean path of the East Auckland Current from the Tasman Front to the Chatham Rise,
visiting the three quasi-stationary anticyclones on the way.

1. **Find the path.** From the 31-day mean of the daily surface velocities, trace the ridge of mean speed
   from ~172.5 E, 33.8 S eastward, around the Bay of Plenty anticyclone, south along the east coast of the
   North Island (East Cape Current), past the Wairarapa eddy, and east along the Chatham Rise to ~180 E.
   Smooth it to a polyline of ~40 points. This is both the camera track and the highlight corridor.
2. **Find the three eddies** as closed `zeta` highs in the 31-day mean inside search boxes: North Cape eddy
   172–176 E, 33–35.5 S; East Cape eddy 176–179.5 E, 36–38.5 S; Wairarapa eddy 176–180 E, 39.5–42 S.
   Camera holds 10 s on each, framed at ~4° width. If one box has no closed high, hold on the strongest
   anticyclonic vorticity in the box and flag it in the preview.
3. **Advect with 4-day running-mean currents** (daily file), advancing through the month during the shot
   (h 90 → 330). Tides and short-lived meanders are filtered; the eddies still drift slowly.
4. **Highlight the corridor.** Weight `w = exp(-d² / 2σ²)` with `d` the distance from the path and
   σ = 60 km. Particle brightness × (0.25 + 0.75 w). Colour: full SST hue inside, desaturated toward grey
   outside (mix with luminance by 1 − w). Lifetime × (0.4 + 0.6 w), so particles outside the corridor die
   young and transient structures never build up in the picture. Respawn probability also ∝ (0.3 + 0.7 w)
   so the corridor stays populated.
5. **Camera speed** along the path is constant between holds (~0.6 px/frame apparent), slower than the
   particles, so the current visibly overtakes the camera.

## Shot list

Regions are lon E / lat S boxes resolved through `lon_rho`/`lat_rho`. Output 1920×1080, 24 fps. "Flight"
rows are transitions; they have no caption.

| # | Chapter | Model time | Dur. | Framing (lon, lat) / camera | Time rate | Field |
|---|---------|-----------|------|-----------------------------|-----------|-------|
| 1 | Cold open — Cook Strait | hour of max strait speed in h 0–48, +30 h | 20 s | 173.2–176.0 E, 40.6–41.9 S, locked | 0.06 h/frame | hourly |
| — | Flight: crane up to the domain's full width | +10 h | 5 s | arrive framed on Northland, 162–185 E wide (~9° tall) | 0.08 | hourly |
| 2 | The wide (tilt) | +30 h | 30 s | full-width landscape crop tilting slowly south from Northland (top of frame 33.5 S) to Stewart Island (bottom of frame 48 S); labels fade in one by one as they enter; colour key + progress bar on | 0.05 | hourly |
| — | Flight north-west to the Tasman Front | +20 h | 6 s | descend to 4° width at 172.5 E, 33.8 S | 0.15 | blend to 4-day mean |
| 3 | Three permanent eddies + | h ≈ 90–330 | 75 s | per the EAUC spec: North Cape eddy hold 10 s → follow 10 s → East Cape eddy hold 10 s → follow south 12 s → Wairarapa eddy hold 10 s → follow SE 8 s → turn east along the rise 15 s | 0.13 | 4-day mean, corridor highlight |
| 4 | Collision zone — Subtropical Front | h ≈ 330–360 | 25 s | 173–185 E, 42–45.5 S, slow track east to the Chathams; corridor highlight released | 0.05 | blend to 31-day mean (mean flow) |
| — | Flight west across the South Island to Cook Strait | +20 h | 7 s | climb to ~10° width, descend to 4° | 0.12 | blend to hourly |
| 5 | Cook Strait — 48 hours | 48 h | 30 s | 172.5–176.5 E, 40–42.5 S, locked | 0.07 | hourly |
| — | Flight west to Kahurangi | +6 h | 4 s | 171–174 E, 40–41.5 S | 0.06 | hourly |
| 6a | Kahurangi — surface | ≈ 10–13 Jan equivalent window*, 24 h | 8 s | locked; the section line at 40.8 S draws itself over the last 2 s | 0.12 | hourly |
| 6b | Kahurangi — cross-section | 10–16 Jan | 17 s | section 40.8 S, 171.2–172.25 E, 0–300 m; 1 s dissolve in and out, section top edge = the line | daily, interpolated | daily |
| — | Flight south along the West Coast to Foveaux Strait | +25 h | 7 s | | 0.15 | hourly |
| 7 | Southland Current | +80 h | 20 s | 166–172 E, 44–48 S, gentle push-in | 0.17 | hourly |
| — | Flight south-east to the Campbell Plateau edge | +20 h | 6 s | | 0.14 | hourly |
| 8 | Subantarctic Front | +100 h | 20 s | 175–185 E, 46.5–51.5 S, slow track north-east | 0.21 | hourly |
| — | Flight: crane up to the domain's full width while time accelerates to h 744 | to h 744 | 8 s | arrive on the central crop, 37–46 S (both main islands in frame) | ramp to ~2 | hourly |
| 9 | The month (rewind) | h 744 → 0 → 744 | 3 s + 25 s | full-width landscape crop, 37–46 S, locked; progress bar rewinds in 3 s (trails fade during rewind), then the month plays forward | 6 h/frame, sub-stepped | hourly |
| 10 | Ending — the domain | h 744 frozen | 10 s | 1 s dissolve from the month into the whole domain in portrait (918 × 1080, black at the sides): just the currents as the LIC flow texture of animate_run_lic.py in its single-hue blue mode, streaks crawling in the frozen field (no text), particles drifting in the frozen field; 1 s fade to black | frozen | — |
| 11 | Credits | — | 10 s | full black; authors and credits written bottom-centre, four groups 2 s apart; fade out | — | — |

\* Model time is monotonic through the film, so chapter 6a cannot literally be 10–13 Jan if the clock has
passed it. Resolve by ordering: budget the hours so the clock reaches ~h 216 at chapter 6a (adjust the
rates in chapters 3–5 accordingly), or pick the strongest upwelling event that falls where the clock is.
The cross-section itself (6b) may show 10–16 Jan regardless, since it is a different plane and its own
dates are in its caption.

Total ≈ 5:20 before music trimming. If it must be shorter: cut the follow segments in chapter 3 to 6 s
each, chapter 4 to 18 s, chapter 8 to 15 s (≈ 4:40).

### Chapter 6b — the cross-section, rendered with the particle method
Same renderer in the vertical plane: cross-shelf velocity (positive onshore) and `w` on the section,
interpolated in time from daily means. Screen mapping: 100 km → 1920 px, 300 m → ~1000 px (vertical
exaggeration ≈ 190×, state the actual value). Particles coloured by temperature with the film colormap;
brightness = speed in screen px/frame so vertical motion is visible; black background; isotherms every
1 °C as thin grey lines moving with time; bottom dark grey; coast at right. The surface offshore flow and
deep onshore return should read as one overturning cell without arrows.

## Captions (white, bottom-centre)

1. **Cook Strait** — The tide arrives at the two ends of the strait almost half a cycle apart. The sea-level
   difference drives currents through the Narrows that reach {max hourly speed in the strait} m/s in this
   simulation.
2. **New Zealand — surface currents, January 2026** — Moana ROMS, 5 km resolution, hourly output.
   Colour: sea surface temperature. Brightness: current speed.
3a. **North Cape eddy** — The first of three quasi-stationary anticyclones along the East Auckland Current.
   Sea level at its centre: {centre zeta − ring mean} m above the surroundings.
3b. **East Auckland Current** — Subtropical water from the Tasman Front, flowing east past Northland at
   {max 31-day mean speed in the jet} m/s. Currents shown are 4-day means; the corridor is highlighted.
3c. **East Cape eddy** — A persistent anticyclone off the Bay of Plenty, ~{diameter from the closed zeta
   contour} km across, around which the current turns south at East Cape.
3d. **East Cape Current** — The continuation of the East Auckland Current down the east coast of the
   North Island, carrying the eddies with it. Mean speed {x} m/s.
3e. **Wairarapa eddy** — The largest of the three, about 200 km across (*fixed*), east of Wellington.
   Water circles its rim at {max ring mean speed} m/s.
4. **Subtropical Front — Chatham Rise** — Where the subtropical water from the north meets subantarctic
   water from the south. The Chatham Rise, a 1,000 km submarine ridge (*fixed*), holds the front in place.
   Surface temperature drops {SST at 42.5 S − at 44.5 S, 175–180 E} °C across it; currents shown are the
   January mean.
5. **Cook Strait, 48 hours** — Four tidal cycles. The residual flow — what remains after flood and ebb
   cancel — runs south through the strait at {31-day mean along-strait speed} m/s.
6. **Kahurangi upwelling** — South-westerly winds push the surface layer offshore; water from 50–100 m
   rises along the shelf to replace it, lifting the 14 °C isotherm by {depth change 10→13 Jan at 171.9 E} m
   on 13 January. Vertical scale exaggerated {x}×.
7. **Southland Current** — Despite its name, mostly subtropical water that has rounded the South Island.
   It follows the shelf edge north-east within about 50 km of the coast (*fixed*) at {max mean speed,
   170–172 E, 45–46.5 S} m/s, to the Chatham Rise.
8. **Subantarctic Front** — The northern edge of the Antarctic Circumpolar Current, steered by the
   Campbell Plateau and the Bounty Trough. January mean speed {max mean speed in the box} m/s — the
   strongest sustained flow in the model domain.
9. **1–31 January 2026** — Mesoscale eddies 100–200 km across turn over in days to weeks; the tide, in
   hours. 745 hourly fields in 25 seconds.
10. (no caption: the portrait ending is just the currents)
11. **Credits** (on full black, four groups 2 s apart; Suman, 2026-11-08) — *Moana 2.0 · ROMS test run (Nikki_run, no
    rivers) · surface currents and SST, 1–31 January 2026* / *Particle trails advected by the modelled surface
    currents.* / *Special thanks to John Wilkin, Julia Levin, Eli Hunter, Youstina Elzahaby.* / *Nikki Nicolova &
    Suman Shekhar · Rutgers University Ocean Modeling Group · 2026*. Logos later.

## Output and workflow

Because the film is one continuous simulation, render it as one pass to a frame sequence, but write a
chapter index (`video/film/chapters.json`: start/end frame per row of the table) so individual chapters can
be re-rendered by replaying the simulation from a saved particle/canvas checkpoint at the chapter start
(save a checkpoint at every chapter boundary). Final: `video/film/nz_currents_film_v3.mp4` (libx264,
crf 18).

Modes: `--preview CHAPTER` renders one mid-chapter frame at full resolution with its caption (for flights,
the frame at the apex of the crane-up); `--storyboard` renders every preview into one contact sheet;
`--draft` renders the whole film at half resolution, every 4th frame, for checking motion and the flights.
Workflow: storyboard → Suman approves framing, path and caption text → draft → full render (multi-hour;
write frames with PIL rather than matplotlib if easy).

## Decisions made (change only if Suman says so)

- 16:9, 1920×1080, 24 fps, ocean filling the frame in every shot (no pillarboxing, no side panels);
  music-only; ~5 min; vertical cut later.
- Rainbow SST in every chapter; the ending (Suman, 2026-11-08) is 10 s of the LIC flow texture (animate_run_lic.py, single-hue blue) on the zoomed-out
  portrait of the whole domain, then a full-black credits screen. The only pillarboxed shot is that ending.
- Continuous drone flight; the only dissolves are into/out of the cross-section; the only cut-equivalent is
  the 3 s rewind before the month.
- Renderer defaults: `DECAY = 0.96`, `GAMMA = 1.2`, `SPEED_MAX = 0.5`, `GAIN = 3`, `LIFE = (150, 400)`,
  `FADE = 20`, soft tone map; density ≈ 1 particle per 120 world pixels at the base zoom.
- Wide views look like the particle video (Suman, 2026-11-08): trails at most 9 model cells long, drift at most
  1 model hour per frame (the gain drops below 3 when the clock runs fast), at least 0.15 particles per cell, and particle lifetimes that shrink with a faster clock so they
  never exceed the particle video's lifetime in model hours (long-lived particles gather on convergence lines).

## Open questions for Suman (after the storyboard exists)

1. Chapter 1: which hour has the cleanest flood through the Narrows? Preview three candidates.
2. Chapter 3: do all three eddies appear as closed zeta highs in the 31-day mean? If the North Cape eddy
   doesn't, keep the hold on the strongest anticyclone in its box, or drop to two eddies?
3. Chapter 3: the model's East Auckland Current sits ~1° offshore of its observed position. Caption as
   "in this simulation" or add a line noting the offset?
4. Chapter 6a timing versus the monotonic clock (see the table footnote).
5. Credits wording, logos, "Aotearoa" in the title.

## Working notes

- Strong bands along the northern open boundary (33 S, 168–172 E) in the January mean may be in the
  nudging zone; keep chapter 3's framing south of 33.5 S.
- 31 daily means is a short average; small closed rings in the mean are transients. Only the three
  anticyclones in chapter 3 are described as persistent.
- Keep each change traceable to a row in the table. No features beyond the shot list.