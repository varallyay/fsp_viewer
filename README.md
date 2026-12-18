# FSP Viewer

<img src="icon.png" width="96" alt="FSP Viewer icon: a black square on a yellow background">

**Version 0.2.14** — see [Version History](#version-history).

View Ansys Lumerical FDTD project files (`.fsp`), plot their results and save their geometry as GDS **without a Lumerical license** — as a ready-to-run application that needs no Python, for Windows, macOS and Linux (see [Download](#download)), or as a Python program on any system.

- `fsp_gui.py` — **FSP Viewer**, the application: four geometry views, a parameter inspector, result plots, geometry export, installation and updates.
- `fsp_model.py` — the data model of the viewer, without windows: structures, ports and monitors, the recorded fields, power, transmission and mode expansions; a library for scripts.
- `fsp_reader.py` — reads `.fsp` files; a command-line inspector and a library.
- `fsp_export.py` — saves the geometry as a GDSII file or as a gdsfactory script.
- `fsp_plots.py` — writes a fixed set of result figures from the command line.
- `build_app.py` — builds the applications without Python for a release (`requirements-build.txt`, `.github/workflows/release.yml`).

---

## Download

Every [release](https://github.com/varallyay/fsp_viewer/releases/latest) carries FSP Viewer as an application that needs **no Python**:

| System | File | Install |
| :--- | :--- | :--- |
| **Windows** (x64) | `FSP-Viewer-<version>-windows.zip` | Unpack anywhere, start `FSP Viewer.exe` |
| **macOS**, Apple silicon (macOS 14+) | `FSP-Viewer-<version>-macos-arm64.dmg` | Open it, drag **FSP Viewer** to **Applications** |
| **macOS**, Intel | `FSP-Viewer-<version>-macos-x86_64.dmg` | The same |
| **Linux**: Debian, Ubuntu, Mint, … | `fsp-viewer_<version>_amd64.deb` | `sudo apt install ./fsp-viewer_<version>_amd64.deb` |
| **Linux**: Fedora, RHEL, openSUSE, … | `fsp-viewer-<version>-1.x86_64.rpm` | `sudo dnf install ./fsp-viewer-<version>-1.x86_64.rpm` (openSUSE: `sudo zypper install …`) |

The applications **update themselves**: once a week they look at the newest release, and if there is a newer version they offer to download and install it (see [Updates](#updates-from-github)). Details in [Applications without Python](#applications-without-python). On other systems, or to change the program, use the Python files (below).

---

## Requirements

```bash
pip install numpy scipy h5py matplotlib
```

- **Python 3.10+** with Tk (included in the installers of python.org and in Anaconda; on Linux: `sudo apt install python3-tk`).
- **numpy** and **matplotlib** (with Pillow, which matplotlib brings along) are needed by the viewer; **h5py** to read monitor fields from `.h5` files; **scipy** for the overlap of fields with port modes.
- **gdsfactory** only to *run* a geometry script the viewer saved (`pip install gdsfactory`); saving it needs nothing.
- macOS, optional: **PyObjC** (`pip install pyobjc-framework-Cocoa`) shows *FSP Viewer* instead of *Python* in the menu bar.

---

## Starting the Viewer

```bash
python3 fsp_gui.py                       # an empty window; open a file with Open .fsp…
python3 fsp_gui.py model.fsp             # opens model.fsp at once
python3 fsp_gui.py model.fsp fields.h5   # ... with the monitor data of fields.h5
```

A file name given after `fsp_gui.py` is opened immediately. The monitor fields are looked up by themselves: `model.h5` next to `model.fsp`, the `.h5` file named inside the project, or `model_output.h5` (the name Lumerical gives it) next to the project or in the folder `model/`. A project without results names no field file, so a `model_output.h5` left beside it by an earlier run is not opened by itself; **Open .h5…** still opens it. Without an `.h5` file everything stored in the `.fsp` itself still works (geometry, settings, port modes, source pulse).

| Option | What it does |
| :--- | :--- |
| `--install` | Install the application for you, then exit |
| `--install-systemwide` | Install it for all users (Linux: with `sudo`), then exit |
| `--uninstall` | Remove the installed application, then exit |
| `--update` | Install a newer version from GitHub over the installed one, then exit |
| `--version` | Show the version number |

---

## Installing

Installed, the program starts like any other application — from Launchpad or the application menu, as **FSP Viewer** with its own icon (a black square on a yellow background) instead of *python*.

At the first start the viewer asks whether to install it: **systemwide**, **only for you**, or not at all. The same is available later in **Help > Install FSP Viewer…** and **Help > Uninstall…**, and from the terminal with the options above.

| | Systemwide | Only for you |
| :--- | :--- | :--- |
| **macOS** | `/Applications/FSP Viewer.app` | `~/Applications/FSP Viewer.app` |
| **Linux** | `/opt/fsp_viewer` + `/usr/local/share/applications/fsp_viewer.desktop` | `~/.local/share/fsp_viewer` + `~/.local/share/applications/fsp_viewer.desktop` |

- Installing copies `fsp_gui.py`, `fsp_model.py`, `fsp_reader.py` and `fsp_export.py` and writes a launcher that runs them with the Python interpreter that did the installation (the one that has numpy and matplotlib). Nothing is compiled.
- **macOS**: the bundle gets the icon with a transparent margin and rounded corners (`APP_ICON_MARGIN = 0.1`, `APP_ICON_ROUNDING = 0.20`), so it has the size of native icons in the Dock and in Launchpad. `.fsp` files can be opened with it from Finder (*Open With*).
- **Linux**: systemwide installation needs administrator rights: `sudo python3 fsp_gui.py --install-systemwide`. The menu entry opens a `.fsp` file passed to it. The installation also adds the terminal command `fsp_gui` (in `/usr/local/bin`, or `~/.local/bin` for a personal installation), which is the way to start it where there is no application menu, such as WSL: `fsp_gui model.fsp`.
- The folder you installed from can be moved or deleted afterwards. The file `~/.fsp_viewer.json` remembers that the question was answered, what is installed and when updates were last looked for.

### Updates from GitHub

FSP Viewer looks for a new version on <https://github.com/varallyay/fsp_viewer> **once a week**, at the start, without holding up the window. If there is one, it shows this and the new version and offers **Update now**, **Not now** or **Skip this version**; after the update it offers to **restart**, and reopens the file that was open.

Where the new version comes from depends on how FSP Viewer runs:

| Running as | Updates from | How |
| :--- | :--- | :--- |
| **Python program** (`fsp_gui.py`, installed with `--install`) | the **main branch**: a newer `APP_VERSION` in `fsp_gui.py` there | the program files are downloaded and installed over the installed copy |
| **Application** from a release (`.zip`, `.dmg`, `.deb`, `.rpm`) | the **newest release** | its own package is downloaded (progress in the status bar) and put in place, see below |

So a new `fsp_gui.py` pushed to GitHub reaches the Python copies at once, and the applications when a release is made from it.

- **Windows** and **macOS**: the application asks **Restart now** or **When I quit**; the folder `FSP Viewer` (or `FSP Viewer.app`) is replaced by the new version as soon as the program has closed, and with *Restart now* the new version starts with the open file. Its folder must be writable for you; otherwise (e.g. in `C:\Program Files`, or an app on macOS that was not moved to Applications) it opens the download page (macOS: the downloaded disk image) instead.
- **Linux**: the new `.deb` / `.rpm` is saved in `~/Downloads` and installed by the package manager (`apt`, `dnf`, `zypper`), which asks for your password in a window (`pkexec`). Without that window it shows the command to run, e.g. `sudo apt install ~/Downloads/fsp-viewer_<version>_amd64.deb`.
- If the release does not (yet) hold the package for your system, the download page is offered instead.

- **Help > Check for Updates…** looks at once and also says when the program is up to date.
- The checkbox *Look for new versions on GitHub every week* in these dialogs turns the weekly look off or on; `UPDATE_CHECK_DAYS` at the top of `fsp_gui.py` sets the interval.
- A Python copy downloads all program files and checks them first; unless every one arrives, nothing is changed.
- A copy that is not installed does not replace itself: it tells you that a newer version exists and opens the GitHub page. Started from a folder with a newer version than the installed one, it offers to update the installed copy from itself.
- `python3 fsp_gui.py --update` does the same from the terminal.

---

## The Viewer Window

### Toolbar
| Control | What it does |
| :--- | :--- |
| **Open .fsp…** (Ctrl/Cmd+O) | Open a Lumerical FDTD project |
| **Open .h5…** | Load or switch the monitor field file of the project |
| **Save Geometry ▾** | Save the displayed structures as a GDS file or as a gdsfactory script (see below) |
| **Object** | The port, monitor or `FDTD::ports` (the S-parameters) whose results are listed, named as in the model; *All objects* lists only the analyses of the whole model. A click on a port or monitor in the views selects it; it is highlighted in the four views |
| **Result** | The results of the object that the open files hold or that can be calculated from them, then the analyses of the whole model (see *Result plots*) |
| **λ** | The wavelength of single-wavelength field plots, from the frequencies of the monitors |
| **Plot** | Draw the selected result |
| **Export Data** | Copy the numbers of every graph of the current plot to the clipboard as tab-separated tables (for a spreadsheet): one table per graph, or per set of graphs drawn from the same numbers, each starting with a `# title` line and separated by an empty line |

The window title names the open project, and the `.h5` field file in brackets when one is open: `FSP Viewer — model.fsp (model_output.h5)`.

### Status bar
The thin bar at the bottom says what the program is doing — opening a file, drawing the views, computing a plot (⏳, with a busy cursor) — and afterwards what came of it: the project loaded (structures, ports, monitors, time taken), the plot drawn, a file saved, data copied, or why a plot could not be made. On the right it shows the size of the model (layers, ports, monitors), with the pointer over a 2D view also how much that view stretches one axis (e.g. `XY view: y ×6.3`, or `1:1`), and the `.h5` field file that is open, or why there is none (not found, found but not opened because the project holds no results, or `h5py` missing).

### Geometry views
Four linked views of the model, with lengths in µm:

- **XY (top)**, **XZ (side)** and **YZ (cross-section)**: drag to pan, scroll to zoom, **Fit** resets the view; the position of the pointer is shown in the header, the stretch of the axes in the status bar. The XY view has **Zoom Core**, which stretches y around the waveguide so that narrow tapers become visible.
- **3D**: drag to rotate, right-drag to pan, scroll to zoom, **Reset view**; **Slabs** shows or hides the full-wafer layers (substrate, cladding). Badges give the size of the scene.
- **Structures**: layer-builder layers with their GDS polygons, and rectangle and polygon objects, also inside structure groups. Each material has a colour; a shape inside another one (an active layer in its cladding) is drawn on top. Disabled objects are not shown.
- **FDTD region**: the dashed orange box.
- **Ports**: yellow, with their name and an arrow for the direction; a click on a port selects it. A port that is disabled in the project is dimmed and marked *(off)*.

### Model Parameters Editor
A read-only inspector with line numbers and syntax colours:

- **Summary** — layers and their materials, GDS polygons, structures, the FDTD region (size, time, band, mesh, PML, symmetry), ports, mode source and monitors.
- **All Objects & Props** — every object of the model tree with all its properties and result arrays.
- **Materials** — the material database stored in the file.
- **Filter** shows only the lines that contain a text; **Copy Text** copies the page to the clipboard.

### Result plots
The plot is drawn in the large panel on the right, with the matplotlib toolbar (zoom, pan, save as image); **Legends can be moved**: drag one with the pointer to where it hides no important curve (not while the zoom or pan of the toolbar is on); the place is remembered for that result until the program closes, so it stays there when the plot is drawn again (e.g. at another wavelength, or in the separate window), and Copy Picture copies it where it is. **↗ Separate Window** opens it in a window of its own; **Copy Picture** copies it to the clipboard as a picture (200 dpi; on Linux this needs `xclip` or `wl-clipboard`), with **White** checked on a white background for white slides and documents (dark text, axes and grid; bright curves, outlines and structures darkened; the colour maps keep their colours; the plot on the screen stays dark; the choice is remembered), and **📋 Export Data** copies the numbers of all its graphs as tables (e.g. *All planes — T along x and vs λ*: the table along x and the table against λ; *All ports — mode profiles*: one table of n and \|E\|² per plane). Colour maps are exported on at most 200 × 200 points each. **Colors** chooses the colour map of the colour plots (fields, refractive index, XZ propagation): *Default* keeps each plot's own (viridis for n, inferno for \|E\|², magma for the field components), or plasma, viridis, inferno, magma, cividis, turbo, jet, Spectral, rainbow, hot, coolwarm, RdBu, bone, gray; **Reverse** runs the scale the other way. The plot is recoloured without being computed again, and the choice is remembered.

**Mode** — the results of the stored modes of a port or mode expansion monitor (*mode profiles*, *expansion …*, *group index*, *phase*, *All planes — expanded on a mode of …*) show a row **Mode** above the plot when there is more than one mode: *All N modes* shows every stored mode (the mode profiles in rows when there are more than four), or one mode alone is chosen from the list, where each mode is named with its number, n_eff and main transverse field component (e.g. `mode 11 · n_eff = 2.1962 · E_z 96 %`); **◀ ▶** step to the previous / next mode. The choice is kept for that port or monitor, in all its results, and Export Data copies the modes shown.

The **Result** list is made for the open files: it lists what the selected object has, named as Lumerical names it (`getresult`), and marks where each result comes from — **[fsp]** stored in the `.fsp`, **[h5]** stored in the `.h5` field file, **[calc]** calculated by the viewer from them. Lumerical does not store `P`, `T`, the mode expansions or `S`: it calculates them from the fields when asked, and so does the viewer (a `power` result stored with a monitor is used as it is).

| Object | Result | What it shows |
| :--- | :--- | :--- |
| port, field monitor (y-z plane) | **E**, **H** | \|E\|² (\|H\|²) and its components in the plane at the chosen λ, zoomed to the field, with the material outlines of the port at that x |
| | **P** | The Poynting vector Px, Py, Pz in the plane |
| | **T** | Transmission T = P / P_source against λ, linear and dB; dashed: the part in each stored mode of the port at that x. Fields from an `.h5` file are normalised to the source spectrum and the stored `P0` is not, so there T = P / P(port at the source), the injected power |
| port | **expansion for port monitor** | T_forward (towards +x) and T_backward (towards −x) of each stored port mode: the recorded field expanded on the modes |
| field monitor at the x of a port | **expansion on the modes of …** | The same with the modes of that port |
| port, field monitor | **expansion on the modes of … (another cross-section)** | The same with the modes of a port or mode expansion monitor at another x, interpolated onto the plane: how much of the field looks like that mode, e.g. like the mode of the output port part-way along a taper. Where the cross-sections differ this is an overlap, not the power of an eigenmode of the plane |
| port, mode expansion monitor | **mode profiles** | The refractive index and \|E\|² of every stored mode (or of the one chosen in the row *Mode*), with n_eff; or \|Ex\| … \|Hz\| of each mode |
| | **group index — between two planes** | n_g(λ) of each stored mode, n_g = (c/L) dφ/dω, from the phase φ it gains between two y-z planes chosen in the row *Between planes* above the plot (at first: the two planes farthest apart in the stretch of uniform cross-section around the port or monitor; **Auto** goes back to them). The values at the chosen λ and the band averages are in the legend; beside them the power in each mode at both planes, because a mode with little power has a noisy phase. See [Group index of the modes](#group-index-of-the-modes) |
| | **phase — between two planes** | The phase φ = arg[a(B)/a(A)] each mode gains between the two planes, unwrapped, and what is left of it after a straight line in ω (the group delay) is taken out: its curvature is the group-velocity dispersion, its scatter the noise |
| source port | **time_signal, P0** | The stored pulse of the source and its stored power spectrum |
| `FDTD::ports` | **S** | \|S_i1\|² of every port mode, from the port mode expansions: the power leaving through each port in each mode over the power the source injects (magnitudes; the mode phases are not stored) |
| other 2D monitors (x-y, x-z planes) | **E**, **H** | \|E\|² (\|H\|²) along the device in dB and linear, with the ports and field monitors marked, and on an x-y plane the outlines of the structures it cuts (the components the monitor recorded); at the frequencies the monitor recorded — often only one, then named in the Result list. Read from the `.h5` field file, or from the `.fsp` itself when the project keeps the monitor data there (one frequency is read at a time) |
| *whole model* | **All planes — T along x and vs λ** | T through every port and field-monitor plane along the device at λ (open diamonds: the part in mode 1 of the port at that x), and their spectra |
| | **All planes — E** | \|E\|² in up to eight planes side by side |
| | **All planes — \|S_i1\|² from their power** | P_i / P_source of every plane in dB, and the part in the stored mode |
| | **All planes — expanded on a mode of a port** | Every plane expanded on one mode of a port, chosen in the row *Mode* (at first mode 1; e.g. mode 1 of the output port), along x at λ next to all the power through the plane, and against λ: where along the device the light takes the shape of that mode |
| | **All ports — mode profiles**, **Top view**, **Source** | The modes of all ports; the layout with the FDTD region and ports; the source pulse |

### Group index of the modes

The group index of a waveguide mode is measured from the phase the mode gains along a stretch of the waveguide whose cross-section does not change: φ(ω) = arg[a(x_B) / a(x_A)] = β(ω)·L + 2πm, so n_g = (c/L)·dφ/dω (the 2πm drops out of the slope; the arbitrary phase of the stored mode cancels in the ratio). In the viewer:

1. **Object**: the port or mode expansion monitor whose modes you want, e.g. `modes_half_out`, the monitor in the middle of a uniform section. Its **mode profiles** show which mode is which (TE-like: E_y dominates; TM-like: E_z; the order is that of the mode solver, not a physical one).
2. **Result**: *group index — n_g of the modes between two planes*. The row **Between planes** appears above the plot with two planes already chosen: the two y-z field monitors farthest apart where the structures have the same cross-section as at the monitor (e.g. `yz_base_in` and `yz_base_out`, L = 200 µm). It says whether the cross-section between the two planes is uniform; if it changes (a taper), n_g is only an average over the stretch.
3. Read **n_g** of each mode at the chosen λ (the **λ** selector) and its band average in the legend; **📋 Export Data** copies n_g(λ), the point-by-point n_g and the power of every mode at both planes as a table, with a summary line per mode.
4. Trust the modes that carry power: the right panel shows the power in each mode at both planes. The two should be equal (the modes do not exchange power in a uniform stretch); a mode far below the others has a noisy phase (thin line on the left: the point-by-point derivative) and a less certain n_g.
5. *phase — arg a(B)/a(A) of the modes between two planes* shows the phase itself and what is left of it after the straight line; choose other planes in the row (e.g. half the section) to check that n_g does not depend on L.

Every port and monitor keeps its own list of frequencies — Lumerical spaces the port frequencies evenly in frequency and the monitor frequencies (by default) evenly in wavelength, in the opposite order — so a field is always taken at the chosen frequency, not at the same place in the list (the plot titles give the exact wavelength). The H of an `.h5` field file is written multiplied by Z0; the viewer finds this from the ratio of E to H and divides it out where absolute units matter (the mode expansion).

Besides the ports, the frequency-domain field monitors in y-z planes (e.g. `yz_input`, `yz_half_out`, … along a taper) are shown in cyan in the views and can be chosen in the **Object** list. Their fields are read from the `.h5` file or, when the project stores them itself, from the `.fsp`.

Large projects (many GB of field results) are not read into memory: the file is memory-mapped, and a result is read when a plot needs it — a field at one wavelength is read alone, not the whole spectrum.

Structure groups are drawn where they place their objects: the translation and rotation of a group (and the rotation of a rectangle or polygon itself) are applied, so a shifted or rotated coupon is shown as such.

### Saving the geometry
**Save Geometry ▾** (also in the File menu) saves the structures shown in the views in one of two formats:

- **GDS file (.gds)** — every outline as a GDSII polygon.
- **Python script for gdsfactory (.py)** — a script that rebuilds the layout and writes the same GDS when run. Each outline is cut into `gf.components.rectangle` and `gf.components.taper` pieces wherever these reproduce it exactly (a waveguide with tapered ends becomes rectangle + taper); only an outline that cannot be resolved this way, or whose taper widths are not an even number of nanometres, is written with `add_polygon`.

Shapes of a layer builder keep their GDS layer numbers, and its unpatterned slabs are left out. Rectangle and polygon objects get one GDS layer per material and z range, numbered from 1 in the order of the model tree; the script lists them with material and z range. Disabled objects are not saved. The same export runs without the viewer:

```bash
python fsp_export.py model.fsp model.gds            # GDSII
python fsp_export.py model.fsp model_geometry.py    # gdsfactory script
```

### Menus
- **File**: Open .fsp File…, Open .h5 Field File…, Save Geometry as GDS File…, Save Geometry as Python (gdsfactory) Script…, Export Plot Data to Clipboard, Settings… (Ctrl+,; on macOS in the **FSP Viewer** menu, Cmd+,), Quit.
- **Help**: About FSP Viewer, Check for Updates…, Install FSP Viewer…, Uninstall…, GitHub Page.

### Settings
**Settings…** opens the settings of the viewer; **OK** saves them in `~/.fsp_viewer.json` and uses them at once:

| Setting | What it does |
| :--- | :--- |
| **Font**, **Monospaced font** | The font of the window, and the one of the parameter editor and the labels in the views |
| **Font size** | Size of the normal text (standard: 10 pt); all text follows it |
| **Interface scale** | Size of everything (text, gaps, plots). *Automatic* follows the display scaling of Windows and Linux (e.g. 150 %); macOS scales by itself. Used at the next start |
| **Views : results plot**, **Views : model parameters** | Where the dividers of the window are at the start; **Use Current Layout** takes them from the window |
| **Colour map**, **Reverse** | The colour map of the colour plots (also chosen with **Colors** in the plot panel) |

The sizes of the window are designed in pixels of a Mac, where a point of a font is a pixel. Windows counts 96 pixels per inch instead of 72 (and more on a scaled display), so there the viewer gives its fonts in pixels and multiplies its gaps and margins by the interface scale: the window keeps the proportions it has on the Mac. It also tells Windows that it scales itself, so a scaled display shows sharp text instead of a stretched picture of the window. When the toolbar is too narrow, the *FSP Viewer & Plotter* title and then the width of the **Result** selector give way, so the **Object** selector stays visible.

### Configuration
The parameters at the top of `fsp_gui.py`:

| Parameter | Default | Meaning |
| :--- | :--- | :--- |
| `APP_NAME` | `"FSP Viewer"` | Window title and name of the installed application |
| `APP_VERSION` | `"0.2.14"` | Version number; decides whether a copy on GitHub is newer (for the applications: the version tag of the release) |
| `APP_ICON_YELLOW`, `APP_ICON_BLACK` | `"#ffd700"`, `"#000000"` | Colours of the icon |
| `APP_ICON_SQUARE` | `0.5` | Side of the black square, as a fraction of the yellow field |
| `APP_ICON_MARGIN` | `0.1` | Transparent margin on each side, as a fraction of the icon size |
| `APP_ICON_ROUNDING` | `0.20` | Corner radius, as a fraction of the yellow field |
| `APP_FILES` | the three `.py` files | The files an installation copies and an update downloads |
| `CONFIG_FILE` | `"~/.fsp_viewer.json"` | Where the answers and the installation are remembered |
| `UPDATE_REPOSITORY` | `"varallyay/fsp_viewer"` | The GitHub project with the new versions |
| `UPDATE_BRANCH` | `"HEAD"` | The branch Python copies update from (`HEAD`: the main branch) |
| `UPDATE_CHECK_DAYS` | `7` | Days between the automatic looks for a new version; 0 turns them off |

The icon is drawn by the program; `icon.png` in this folder is a copy for this page.

---

## Applications without Python

The release files of [Download](#download) are FSP Viewer packed with Python and every library it needs (PyInstaller); nothing else has to be installed. An `.fsp` file given to the program (dropped on it, *Open With*, or on the command line) is opened at once.

**Windows**: a folder with `FSP Viewer.exe` and its libraries, for example on a simulation server; nothing is installed.
- Unpack the `.zip` anywhere (a local disk is faster than a network share) and start `FSP Viewer.exe` in the folder `FSP Viewer`. Keep the folder together: the `.exe` needs the `_internal` folder next to it. A shortcut to the `.exe` can go on the desktop; `"FSP Viewer.exe" model.fsp` opens a file.
- Windows may warn at the first start (*Windows protected your PC*), because the program is not signed: **More info > Run anyway**.
- Messages and error reports go to `%USERPROFILE%\.fsp_viewer.log` (the program has no console window); settings to `%USERPROFILE%\.fsp_viewer.json`.

**macOS**: `FSP Viewer.app` in a disk image; Apple silicon needs macOS 14 or newer.
- Open the `.dmg` and drag **FSP Viewer** onto **Applications**. `.fsp` files can be opened with it from Finder (*Open With*).
- The application is not notarized by Apple (that needs a paid developer account), so at the first start macOS says it *cannot verify* FSP Viewer. Click **Done**, then open **System Settings > Privacy & Security** and click **Open Anyway** next to the message about FSP Viewer (on macOS 14 and older: right-click the app > **Open**). Or in the Terminal: `xattr -dr com.apple.quarantine "/Applications/FSP Viewer.app"`. This is needed once; the updates it installs itself open without asking.
- Messages and error reports go to `~/.fsp_viewer.log`.

**Linux**: `.deb` and `.rpm` packages for x86-64 (glibc 2.35 or newer: Ubuntu 22.04, Debian 12, Fedora 36, RHEL 10, openSUSE Leap 16, or newer).
- They put the program in `/opt/fsp-viewer`, add **FSP Viewer** to the application menu (with its icon, and as a program for `.fsp` files) and the terminal command `fsp-viewer` (`fsp-viewer model.fsp`). Remove it with `sudo apt remove fsp-viewer` or `sudo dnf remove fsp-viewer`.
- Messages and error reports go to `~/.fsp_viewer.log`.

The **Help > Install / Uninstall** menu items of the Python program are not shown in the applications: they are installed and removed as above.

**How they are built.** The GitHub Actions workflow `.github/workflows/release.yml` runs `build_app.py` on GitHub's Windows, macOS (Apple silicon and Intel) and Linux machines whenever a version tag is pushed (`git tag v0.2.9 && git push origin v0.2.9`; the tag must match `APP_VERSION`). On each, `build_app.py` packs the program with PyInstaller (with icon and version information), starts the packed program in a self-test (every library present, the window opens) and makes the packages; on Windows and macOS it also updates a copy of the program from the new package, the way the program does it. On Linux the workflow installs the `.deb` and starts the installed program, and does the same with the `.rpm` on Fedora. When everything has passed, it makes the release of the tag with the packages and the notes of this version from the [Version History](#version-history). Started by hand (*Actions > Release build > Run workflow*) it only keeps the packages as downloads of the run. To build on your own computer (the packages of that system):

```bash
python -m pip install -r requirements-build.txt
python build_app.py                 # -> dist/release/: the .zip (Windows), .dmg (macOS), or .deb and .rpm (Linux)
python build_app.py model.fsp       # the self-test also opens model.fsp and draws every result
python build_app.py --formats deb   # only some packages
```

Linux needs `dpkg-deb` for the `.deb`, `rpmbuild` for the `.rpm` (`sudo apt install rpm`) and `xvfb-run` for the self-test without a display.

---

## Command-Line Tools

**Inspect a project file** (`fsp_reader.py`, needs only numpy):

```bash
python fsp_reader.py model.fsp                   # list all objects in the model tree
python fsp_reader.py model.fsp --summary         # readable settings: layers, GDS polygons, FDTD region, ports, monitors
python fsp_reader.py model.fsp --props FDTD      # every property of objects whose name contains "FDTD"
python fsp_reader.py model.fsp --materials       # list the embedded material database
python fsp_reader.py model.fsp --json out.json   # export everything (arrays over --max-elems are summarised)
python fsp_reader.py model.fsp --npz out.npz     # export every array at full size
python fsp_reader.py model.fsp --gds out.gds     # export layer-builder GDS polygons to GDSII
```

The GDS export writes the layer-builder polygons with their original GDS layer numbers. If the model has no layer builder, it exports the individual rectangle and polygon objects instead, one GDS layer per object, and prints a map of layer → object, material and z range. The script of any script-driven structure group is saved next to the GDS as `<name>_<group>.lsf`, because Lumerical regenerates that geometry from the script and does not store it. Units are a 1 µm user unit and a 1 nm database grid; the export needs nothing beyond numpy.

**Plot results** (`fsp_plots.py`, keep it in the same folder as `fsp_reader.py`):

```bash
python fsp_plots.py model.fsp model.h5 outdir
```

This writes five figures and `port_power_table.txt` to `outdir`: the top-view layout, cross-sections with port modes, the xz propagation in dB, the field profile in each port plane, and the power and port-mode coupling at each port. It is written for the edge-coupler model it was developed on (object names such as `Ridge_SSC`, `input_port`, `output_port2..7`, `dft_xz_propagation`), so other models will need small edits.

**Use it as a library:**

```python
from fsp_reader import FSPFile
f = FSPFile("model.fsp")
fdtd = f.get("::model::FDTD")
print(fdtd["MaxSimTime"], fdtd["xGrid"].shape)
print(f.get("::input_port DFT").results["f"])   # monitor frequencies
print(f.material_index("SSC PH18 TS-PE-SiN"))   # n of a constant-index material
```

**Use the data model in a script** (`fsp_model.py`: no windows, no Tk or matplotlib; h5py for `.h5` fields, scipy for the mode expansion). It is what the viewer computes its results with:

```python
from fsp_model import FSPModelData
m = FSPModelData("model.fsp")                       # opens model_output.h5 (next to it or in model/) itself
print(m.field_planes())                             # the y-z planes with recorded fields
T = m.plane_transmission("port 2")                  # P / P_source at the model frequencies
ex = m.plane_expansion("yz_taper_out", "port 2", 0) # the field of a plane expanded on mode 1 of port 2
print(ex["T_forward"], ex["neff"])
a, b, uniform = m.uniform_planes("modes_half_out")  # the planes at the ends of the uniform section
g = m.mode_group_index(a, b, "modes_half_out", 0, lam_nm=1310)
print(g["ng_at"], g["ng_band"])                     # n_g of mode 1 at 1310 nm, and over the band
```

## Where the data is

- **`.fsp`** holds the full model: object properties, the material database, GDS polygons, mesh, and port mode profiles (E, H and index). Whether it also holds the fields of the DFT monitors depends on how the project was saved: a project saved with its results keeps them (y-z planes, and x-y / x-z planes such as `xy_si`, `xz`, with `Ex … Hz` shaped `(x, y, z, n_freq)` in SI units), else only their coordinates and frequencies are stored and the fields are in the `.h5`.
- **`.h5`** holds the monitor fields. Each `MonitorN` group has `x`, `y`, `z` in µm and float32 arrays `Ex … Hz` shaped `(z, y, x, 2·n_freq)`, with the last axis ordered `[Re f1, Im f1, Re f2, Im f2, …]`. Monitor names and frequencies are not in the `.h5`; take them from the `.fsp`. The fields have no absolute power scale that matches the source power `P0` of the `.fsp`, so powers from them are given relative to the first plane at the source. Every frequency of a component is compressed together: the viewer reads a component whole, once, and keeps it (up to 512 MB in all).

## File format (reverse-engineered)

All integers are little-endian int32, and floats are float64.

| Part | Layout |
|---|---|
| Header | `LUMERICAL file version 1.1\0`, a few int32s, empty table of contents |
| Materials | `Lumerical material data file version 2.0\0`, count, then one property block per material |
| Property block | count, then records: name length (incl. `\0`), name, type, value |
| Record types | 0 string (len + bytes) · 1 double (count + f64) · 2 int (count + i32) · 3 double matrix · 5 int32 matrix |
| Matrix body | label length, label, n_elements, n_dims, dims…, is_real, unknown int, column-major data; **complex = all real parts, then all imaginary parts** |
| Object node | tag `1001`, length 38, `{uuid}`, property block, result count, named matrices, child count, children |

Nodes tagged `1000` (structures and layer-builder internals) start with a partly decoded serialised blob. Rectangles store their index and bounds as `ymin xmin ymax xmax zmin zmax`; polygons store a 2 × N vertex matrix followed by z min and z max; structure groups store their script as text. Record type 11 is a raw byte array (`int32 length + bytes`).

## Limitations

- There is no official specification. The format was decoded from one file saved by a recent Lumerical release, so other versions may differ.
- The reader is read-only; it cannot write `.fsp` files.
- Of the rotations of a structure group or shape, a single one (e.g. about z) is placed exactly; for several the order of the axes is inferred, not confirmed.
- Only rectangles and polygons are decoded; other primitives (circles, rings, waveguides, imported 3D objects) and analysis groups are listed but not exported.
- Check your Lumerical license terms before using this on files covered by them.

---

## Version History

### 0.2.14 — 2026-12-18
- **Every stored mode is shown.** The mode profiles (\|E\|² and index n) showed only the first four modes of a port or mode expansion monitor, the field components only the first three, and *All planes — expanded on mode …* was listed only for the first four modes of each port. Now all stored modes are shown; when there are more than four, the mode profiles are drawn in rows, with the colour bars at the right.
- **One mode alone: the row Mode.** Above the plot of a result of the stored modes (mode profiles, expansions, group index, phase, All planes — expanded on a mode of …) a row **Mode** chooses *All N modes* or one mode alone, listed with its number, n_eff and main transverse component (e.g. `mode 11 · n_eff = 2.1962 · E_z 96 %`); **◀ ▶** step through the modes. The choice is kept for the port or monitor in all its results; Export Data copies the modes shown. A mode keeps its colour in the curves whichever modes are shown (more than eight modes: colours along the turbo map). *All planes — expanded on mode N of <port>* (one entry per mode) becomes one entry per port, *All planes — expanded on a mode of <port>*, with the mode chosen in the row.
- **Copy Picture on white**: a check button **White** beside Copy Picture (in the plot panel and in the separate window) copies the plot on a white background for white slides: dark text, axes, ticks and grid, white legend boxes, bright curves (yellow, light cyan…), port lines, outlines and structures darkened; what lies on a colour map (fields, index contours) keeps its colours. The plot on the screen is unchanged. The choice is remembered.

### 0.2.13 — 2026-12-08
- **x-y and x-z monitors stored in the `.fsp`**: the monitors along the device (e.g. `xy_si`, `xy_inp`, `xz`) are now listed and plotted (E, H in dB and linear) also when their fields are stored in the `.fsp` itself and there is no `.h5` field file; before, they were looked for in the `.h5` only. The Result list marks them [fsp]. A field is read at the chosen frequency alone. An x-y plane shows the outlines of the structures it cuts. A 2D monitor normal to x that is not one of the y-z field planes is listed the same way.
- **Export Data exports every graph of the plot.** Before, a plot of several graphs exported only one of them: *All planes — T along x and vs λ* only the values along x, *All planes — E* and *All ports — mode profiles* only the first plane, *All planes — expanded on mode …* only the spectra, the source plot only the time signal, an expansion plot not the total T, the top view not the FDTD region, and the 2D monitor plot only its dB values. Every graph is now in the export, one table per graph (or per set of graphs drawn from the same numbers, e.g. T and T in dB), each with a `# title` line, separated by an empty line. A plot that fails exports nothing, instead of the numbers of the previous plot.

### 0.2.12 — 2026-12-07
- **Movable legends**: every legend of the plots can be dragged with the pointer, out of the way of the curves. Where it is dropped is remembered for that result while the program runs: it stays there when the plot is drawn again (another wavelength or object, the separate window), and Copy Picture copies it as placed. While the zoom or pan of the toolbar is on, a drag on the legend zooms or pans as before.
- **Fix: *Could not look for a new version … (HTTP error 403)*.** The applications ask the GitHub API for the newest release, and GitHub allows only 60 such questions an hour from one network address without login; behind the shared address of an institute's network the limit is easily used up by others, and GitHub then answers 403. The program now reads the newest release and its packages from the ordinary release pages of GitHub instead, which have no such limit. Copies of 0.2.11 and older can still stop with this error: try again an hour later or from another network, or download the new version from the release page by hand once.

### 0.2.11 — 2026-12-01
- **Fix: mode expansion of fields stored in the `.fsp`.** When a project keeps its monitor fields in the `.fsp` itself (no `_output.h5`), the powers of the mode expansion (T forward and backward, and the amplitudes `a_forward`, `a_backward`) came out 2·10¹² times too large: the power reference is then Lumerical's source power, ½ Re∫(E×H\*)·dA in W, while the fields were integrated on their µm grid without the ½. The new `FSPModelData.flux_unit(name)` converts the field flux to the units of the plane powers; the Poynting flux computed from such fields (for a monitor without a stored `power` result) is now in W too. Fields read from an `.h5` field file give the same results as before.

### 0.2.10 — 2026-12-01
- **Expansion on the modes of another cross-section**: a plane can now be expanded on the stored modes of any port or mode expansion monitor, not only of one at the same x (Result list: *expansion on the modes of … (x = …, another cross-section)*). The mode is interpolated onto the grid of the plane; the plot says when the cross-sections differ, because the result is then an overlap with that mode, not the power of an eigenmode of the plane.
- **All planes — expanded on mode … of a port**: every plane expanded on one port mode, along x and against λ, with all the power through each plane for comparison; e.g. how the light takes the shape of the output Si mode along an output taper.
- **Group index and phase of the modes between two planes**: for a port or mode expansion monitor, n_g(λ) of each stored mode from the phase it gains between two y-z planes, and that phase itself, chosen in a new row *Between planes* above the plot (the stretch of uniform cross-section around the monitor at first). See [Group index of the modes](#group-index-of-the-modes). The mode expansion keeps the complex amplitudes now (`plane_expansion(...)['a_forward']`), and `fsp_model` gains `mode_phase`, `mode_group_index`, `uniform_planes`, `uniform_between` and `cross_section`.
- **The data model is a file of its own, `fsp_model.py`** (`FSPModelData`: structures, ports, monitors, fields, power, transmission, mode expansions), separate from the window. Scripts use it without Tk or matplotlib (`from fsp_model import FSPModelData`); `from fsp_gui import FSPModelData` still works. Installing and updating copy the new file too; a copy of 0.2.9 that updates itself fetches it, because it reads the file list of the new version.

### 0.2.9 — 2026-11-23
- **Copy Picture**: a button in the plot panel and in the separate plot window copies the plot to the clipboard as a picture (200 dpi), to paste into a document or a slide (macOS, Windows; Linux with xclip or wl-clipboard).
- The window starts with 55 % of its width for the views and 75 % of the left side's height for them (Settings changes this).
- A monitor set to record one frequency (e.g. the long `xy`/`xz` planes) says so in the Result list ("at 1310.0 nm only") and in the plot when another wavelength is chosen.
- The S-parameter plot says that \|S11\|², found in the field at the source plane, is only approximate below about −35 dB.

### 0.2.8 — 2026-11-23
- **Fix (Windows): an update could leave the old version in place.** Started from Explorer, the program runs in its own folder, and the helper that swaps in the new version inherited that folder as its current folder; Windows does not rename a folder that a process stands in, so the swap gave up and started the old version again. The helper now runs outside the program folder. Copies of 0.2.7 and older still carry the old helper: replace the folder with the new one from the release `.zip` by hand once (or start the program from a shortcut whose *Start in* is another folder, then update).
- If a downloaded version cannot be put in place (Windows or macOS), the next start says why, and on Windows the new version is kept next to the program folder (`FSP Viewer.update`).

### 0.2.7 — 2026-11-20
- **The Result list is made for the open files**: an **Object** selector (ports, `FDTD::ports`, field monitors, mode expansion monitors and the monitors along the device, e.g. `xz`, `xy_si`) replaces the Port selector, and the **Result** list shows what the object has, named as in Lumerical (`E`, `H`, `P`, `T`, `expansion for port monitor`, `mode profiles`, `S`, and the stored `time_signal`, `P0`), each marked [fsp], [h5] or [calc]; below them the analyses of the whole model.
- **New results**: the Poynting vector in a plane; the expansion of the recorded field on each stored port mode (T_forward, T_backward); the S-parameters of the port modes (`FDTD::ports` › S); \|E\|² and \|H\|² of any monitor along the device; the mode profiles of every stored mode.
- **Fix: the spectra of the field monitors were reversed.** Ports and monitors keep their own frequency lists (ports evenly in frequency, monitors evenly in wavelength, in the opposite order); the fields of the monitors were read by position in the port's list, so their spectra were drawn back to front and normalised at the wrong wavelength. Each field is now taken at its own frequency.
- **Fix: the second stored port mode was shown** (e.g. TM0 with the n_eff of TE0) when a port stores several modes; every stored mode is now shown under its own number and n_eff.
- **Fix: the H of an `.h5` field file is Z0·H**: found from the ratio of E to H and divided out for the mode expansion.
- Field and mode plots open zoomed to the field.

### 0.2.6 — 2026-11-20
- **Settings** (File > Settings…, on macOS in the FSP Viewer menu): fonts, font size, interface scale, the split of the window at the start, and the colour map.
- **Windows**: sharp text on scaled displays (the program declares that it scales itself), and text in the proportions it has on the Mac; the toolbar hides its title and narrows the Result selector before the Port selector is pushed out of the window.

### 0.2.5 — 2026-11-19
- **Applications for every system** in each release, without Python: the Windows `.zip`, a macOS `.dmg` (Apple silicon and Intel) and Linux `.deb` and `.rpm` packages (`/opt/fsp-viewer`, menu entry, `.fsp` file type, the command `fsp-viewer`). `build_app.py` replaces `build_windows.py`; the workflow `.github/workflows/release.yml` builds, tests and publishes them all.
- **The applications update themselves** from the newest release: they download their own package (progress in the status bar) and put it in place — Windows and macOS swap the program folder after it closes and start the new version, Linux installs the package with the package manager.
- **Python copies update from the main branch**: a new `fsp_gui.py` on GitHub is offered without waiting for a release.

### 0.2.4 — 2026-11-19
- **2D views**: the layers · ports · monitors summary and the axis stretch moved from the headers of the XY, XZ and YZ views to the status bar (in narrow views it pushed the pointer position out of sight).
- **Colour maps**: a **Colors** selector (plasma, turbo, jet, Spectral, …) and a **Reverse** check button for the colour plots, in the plot panel and the separate plot window.

### 0.2.3 — 2026-11-19
- **Status bar** at the bottom of the window: what is being done (opening, drawing, computing), its outcome and time, and the state of the `.h5` field file. The file names moved from the toolbar to the window title (long names pushed the Port and Result selectors out of the window).

### 0.2.2 — 2026-11-18
- **Freeze with `.h5` field files fixed** (e.g. a burst-mode run, `model/model_output.h5`): every frequency of a field component is compressed together, so reading one frequency unpacked the whole component. A spectrum took minutes, and closing the frozen window ended in *Fatal Python error: PyEval_RestoreThread*. Now a component is read once and kept, and the power spectrum and S-parameters take about 0.5 s per plane.
- **Power from `.h5` fields** is given relative to the first plane at the source (the `.h5` fields have another scale than the source power; the result was ~10⁴³). For the IMEC taper it agrees with the absolute values of the `.fsp` results within 0.3 % across the band.
- **Source power** now follows the spectrum of the source pulse: the plane at the source shows P / P_source ≈ 1 over the whole band instead of 0.93 at the band edges.
- An `.h5` group is only used for a port or monitor at the same x (a disabled port took the field of `yz_input`); *XZ Propagation* uses only an x-z plane; the older `.h5` plots skip ports that recorded nothing; *Power & Mode Coupling* shows at most 7 wavelengths; a port without a stored mode says so instead of `'yMatrix'`.

### 0.2.1 — 2026-11-18
- **Windows application** without Python: `build_windows.py` (PyInstaller) and the GitHub Actions workflow `.github/workflows/windows.yml`, which attaches `FSP-Viewer-<version>-windows.zip` to each release. The packed program is self-tested during the build (`--self-test`).
- A copy that cannot update itself (the Windows application, or a copy that is not installed) looks for new versions too and offers the download page of the new release.
- Windows: menus show Ctrl instead of Cmd, Ctrl+Q quits; Install / Uninstall are not offered where they are not supported; a packaged program writes its messages to `~/.fsp_viewer.log`.

### 0.2.0 — 2026-11-17
- **Large files**: a project of many GB is memory-mapped instead of read; results are read when a plot needs them, a field at one wavelength alone (a 10.7 GB project opens in under a second with about 0.4 GB of memory, instead of 23 GB).
- **Structure groups**: their children are decoded, and the translation and rotation of the groups (and the rotation of a shape) are applied, so a shifted or rotated InP coupon is shown, exported and summarised where it is.
- **Field monitors** in y-z planes (e.g. `yz_half_out`) are shown in cyan, can be chosen like ports, and their fields are read from the `.h5` or from the `.fsp`; mode expansion monitors with any name (e.g. `monitor_TE`) are shown as ports.
- **New results**: Power Through YZ Planes vs x & λ, Power Spectrum at Selected Plane (P / P_source, with the part in the stored mode), and S-Parameters from Power (\|S_i1\|², mode-resolved \|S_i1\|², \|S11\|² estimate).
- **3D view**: exact drawing order (BSP tree), see-through ports (stippled fills do not work on macOS), and background slabs shown as outlines.
- **2D views**: drawing is clipped to the axes; Zoom Core zooms on the waveguides; Shift / Ctrl+wheel zooms one axis; the header shows how much an axis is stretched; each waveguide layer has its own colour.
- **Startup**: the window comes to the front, also over a terminal in full screen.

### 0.1.0 — 2026-11-13
- **Version numbers** start here: `APP_VERSION` in `fsp_gui.py`, shown by `--version` and in Help > About.
- **Icon**: a black square on a yellow background, for the window, the Dock and the installed application.
- **Installing** on macOS and Linux, for all users or only for you: the program starts from Launchpad or the application menu as *FSP Viewer*, not as *python*. Asked at the first start; also Help > Install / Uninstall and `--install`, `--install-systemwide`, `--uninstall`.
- **Updates** from <https://github.com/varallyay/fsp_viewer>: looked for once a week, offered with Update now / Not now / Skip this version, followed by a restart that reopens the file; Help > Check for Updates and `--update`.
- **Opening a file from the command line**: `python3 fsp_gui.py model.fsp [fields.h5]`; a missing file is reported instead of ignored. The viewer no longer opens `my_simulation.fsp` by itself.
- **Save Geometry**: GDS file, or a gdsfactory script built from rectangles and tapers (`fsp_export.py`).
- **Views**: a shape inside another one is drawn on top; shapes show the material of the database instead of an unused index; disabled ports are dimmed and marked.

### 0.0.9
- The first published version: reader, plots and the viewer with four geometry views, the parameter editor and the result plots.
