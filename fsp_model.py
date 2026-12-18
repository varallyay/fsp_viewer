#!/usr/bin/env python3
"""
fsp_model.py - the data model of FSP Viewer: what a Lumerical FDTD project (.fsp) and its field
file (.h5) hold, and what is calculated from them. No windows: it needs numpy, and h5py for the
fields of an .h5 file and scipy for the mode expansion (both optional), but not Tk or matplotlib,
so scripts can use it on any machine.

  FSPModelData(fsp_path, h5_path=None)
      the structures (as the viewer draws them), ports, field monitors and mode expansion
      monitors; the fields recorded in the y-z planes, their power and transmission; the
      stored modes; the expansion of a recorded field on a stored mode - of the port at that x,
      or of a port or mode expansion monitor at another x (plane_expansion, plane_mode_owners,
      plane_other_owners); the phase and the group index of the stored modes between two planes
      (mode_phase, mode_group_index), and the planes that bound a stretch of uniform cross-section
      (uniform_planes, uniform_between, cross_section).

Example:
    from fsp_model import FSPModelData
    m = FSPModelData("model.fsp")                  # finds model_output.h5 itself
    ex = m.plane_expansion("yz_taper_out", "port 2", 0)
    print(ex["T_forward"])                         # the part of the field in mode 1 of port 2
    a, b, uniform = m.uniform_planes("modes_half_out")
    print(m.mode_group_index(a, b, "modes_half_out", 0, lam_nm=1310)["ng_at"])   # n_g of mode 1

The .fsp file itself is read by fsp_reader.py; fsp_gui.py (the application) and fsp_export.py
(GDS and gdsfactory export) use this model.
"""
import collections
import os

import numpy as np

try:
    import h5py
except ImportError:
    h5py = None

try:
    from scipy.interpolate import RegularGridInterpolator
except ImportError:
    RegularGridInterpolator = None

from fsp_reader import C0, FSPFile, structures as fsp_structures

Z0 = 376.730313668  # impedance of free space (ohm)

# Trapezoidal integration helper (NumPy 1.x / 2.x compatible, as in fsp_plots.py)
TRAPZ = np.trapezoid if hasattr(np, "trapezoid") else np.trapz

# Fill and edge colours of the structure layers (the viewer's views draw them)
LAYER_PALETTE = [
    ("#c0392b", "#ff7675"),  # Core red / coral (SiN / waveguide core)
    ("#2b6cb0", "#74b9ff"),  # Trench / clad blue
    ("#2f9e6a", "#7ee2b0"),  # Green
    ("#8a5cd6", "#c7a8ff"),  # Purple
    ("#d9a21b", "#ffd166"),  # Gold / InP
    ("#1f9fb0", "#7fe0ec"),  # Teal
    ("#c24f9b", "#f5a3d6"),  # Pink
    ("#5c6b73", "#9db4c0"),  # Substrate / BOX slate
]


# ======================================================================
# Scene & Data Extraction from FSPFile (and optional H5File)
# ======================================================================
def _decode_tag1000_shapes(fsp):
    """
    Rectangles and polygons of models built from primitives / structure groups (tag-1000
    objects), placed where the model has them: the translation and rotation of the structure
    groups and the rotation of the shape itself are applied (fsp_reader.structures).
    """
    shapes = []
    for st in fsp_structures(fsp):
        if st["xy"] is None or st["z"] is None:
            continue
        if st["name"] == "rectangle" and st["index"] == "1.0":
            continue  # helper object of the solver
        poly = [(float(x) * 1e6, float(y) * 1e6) for x, y in st["xy"]]
        xs = [pt[0] for pt in poly]
        ys = [pt[1] for pt in poly]
        shapes.append({
            "kind": "rect" if st["kind"] == "rectangle" else "poly",
            "name": st["name"],
            "path": st["path"],
            "enabled": st["enabled"],
            "rotated": st["rotated"],
            "index_str": st["index"],
            "material": None if st["material"].startswith(("<object defined", "?")) else st["material"],
            "alpha": 0.5,
            "xmin": min(xs),
            "xmax": max(xs),
            "ymin": min(ys),
            "ymax": max(ys),
            "zmin": st["z"][0] * 1e6,
            "zmax": st["z"][1] * 1e6,
            "xy_poly": poly,
        })
    return shapes


class FSPModelData:
    """Extracted geometry, ports, monitors, and plotting data for an FSPFile (+ optional H5)."""

    def __init__(self, fsp_path, h5_path=None):
        self.fsp_path = os.path.abspath(fsp_path)
        self.fsp = FSPFile(self.fsp_path)
        self.h5_path = None
        self.h5 = None

        # Without an explicit .h5 file, look for the one that belongs to the project
        self.h5_skipped = None   # a field file that was found but not opened, for the status line
        self.h5_missing = h5_path if h5_path and not os.path.isfile(h5_path) else None  # given, not found
        if h5_path and os.path.isfile(h5_path):
            self.load_h5(h5_path)
        else:
            found = self._find_h5()
            if found:
                self.load_h5(found)

        self.fdtd_box = self._extract_fdtd_box()
        self.ports = self._extract_ports()
        self.mode_monitors = self._extract_mode_monitors()
        self.dft_monitors = self._extract_dft_monitors()
        self.field_monitors = self._extract_field_monitors()
        self.structures = self._extract_structures()
        self._power_cache = None
        self._freqs = None

    def _find_h5(self):
        """The field file of the project, or None. Tried in this order:
        model.h5 next to model.fsp; the file named inside the project (a project with results
        names it in its monitors); model_output.h5, the name Lumerical gives it, next to the
        project or in the folder model/ (where a cloud run puts it).
        A project without results (layout mode) names no file: a model_output.h5 found beside
        it is left over from an earlier run and is not opened by itself."""
        folder, stem = os.path.dirname(self.fsp_path), os.path.splitext(os.path.basename(self.fsp_path))[0]
        candidate = os.path.join(folder, stem + ".h5")
        if os.path.isfile(candidate):
            return candidate
        named = [v for v in (ob.props.get("HDF5DataFile") for ob in self.fsp.objects) if isinstance(v, str) and v]
        for rel in dict.fromkeys(named):
            rel = rel.replace("\\", "/")
            for candidate in (os.path.join(folder, rel), os.path.join(folder, os.path.basename(rel))):
                if os.path.isfile(candidate):
                    return candidate
        for candidate in (os.path.join(folder, stem + "_output.h5"),
                          os.path.join(folder, stem, stem + "_output.h5")):
            if os.path.isfile(candidate):
                if named:
                    return candidate
                self.h5_skipped = candidate
                return None
        return None

    def load_h5(self, h5_path):
        if h5py is None:
            return
        try:
            if self.h5 is not None:
                self.h5.close()
        except Exception:
            pass
        self.h5_path = os.path.abspath(h5_path)
        self.h5 = h5py.File(self.h5_path, "r")
        self._power_cache = None
        for cache in ("_h5_cache", "_h5_group_x", "_power_spectra", "_power_ref", "_expansions",
                      "_h_scale", "_other_monitors"):  # results of the previous file
            self.__dict__.pop(cache, None)
        if hasattr(self, "ports"):  # an .h5 opened later: which monitors have a field now
            self.field_monitors = self._extract_field_monitors()

    def _extract_fdtd_box(self):
        try:
            p = self.fsp.get("::model::FDTD").props
            x0 = (p["GUIx"] - p["GUIwidth"] / 2.0) * 1e6
            x1 = (p["GUIx"] + p["GUIwidth"] / 2.0) * 1e6
            y0 = (p["GUIy"] - p["GUIheight"] / 2.0) * 1e6
            y1 = (p["GUIy"] + p["GUIheight"] / 2.0) * 1e6
            z0 = p["GUIz1"] * 1e6
            z1 = p["GUIz2"] * 1e6
            return (x0, x1, y0, y1, z0, z1)
        except Exception:
            return None

    def _extract_ports(self):
        ports = []
        for idx, ob in enumerate(self.fsp.objects):
            if "portXcoord" not in ob.props:
                continue
            p = ob.props
            short_name = ob.name.split("::")[-1]
            x = float(p.get("portXcoord", 0.0)) * 1e6
            y = float(p.get("portYcoord", 0.0)) * 1e6
            z = float(p.get("portZcoord", 0.0)) * 1e6
            dx = float(p.get("portXspan", 0.0)) * 1e6
            dy = float(p.get("portYspan", 0.0)) * 1e6
            dz = float(p.get("portZspan", 0.0)) * 1e6

            # Find associated DFT monitor and Mode Expansion Monitor
            dft_obj = None
            mode_exp_obj = None
            mode_src_obj = None
            for other in self.fsp.objects:
                if other.name == f"::{short_name} DFT":
                    dft_obj = other
                elif other.name == f"::{short_name} Mode Expansion Monitor":
                    mode_exp_obj = other
                elif other.name == f"::{short_name} Mode Source":
                    mode_src_obj = other

            h5_group = None
            if dft_obj is not None:
                h5_group = dft_obj.props.get("HDF5DataGroup")
            if not h5_group:
                h5_group = f"Monitor{len(ports)}"

            ports.append({
                "name": short_name,
                "full_name": ob.name,
                "index": len(ports),
                "x": x,
                "y": y,
                "z": z,
                "xspan": dx,
                "yspan": dy,
                "zspan": dz,
                "xmin": x - dx / 2.0,
                "xmax": x + dx / 2.0,
                "ymin": y - dy / 2.0,
                "ymax": y + dy / 2.0,
                "zmin": z - dz / 2.0,
                "zmax": z + dz / 2.0,
                "direction": "+" if p.get("portInjectionDirection", 1) else "-",
                "is_source": bool(p.get("isSourcePort", 0)),
                "enabled": bool(p.get("enabled", 1)),
                "h5_group": h5_group,
                "dft_obj": dft_obj,
                "mode_exp_obj": mode_exp_obj,
                "mode_src_obj": mode_src_obj,
            })
        return ports

    def _extract_mode_monitors(self):
        """Standalone mode expansion monitors (e.g. ::model::monitor, ::model::monitor_TM)."""
        mons = []
        port_exp_names = {f"::{pt['name']} Mode Expansion Monitor" for pt in self.ports}
        for ob in self.fsp.objects:
            if ob.name in port_exp_names:
                continue
            if "freqEHnx0" in ob.props and "yMatrix" in ob.props and "zMatrix" in ob.props:
                p = ob.props
                short = ob.name.split("::")[-1]
                xb = p.get("xGridBounds")
                placed = isinstance(xb, np.ndarray) and xb.size > 0  # empty: never put on the mesh
                x = float(xb.ravel()[0]) * 1e6 if placed else float(p.get("left", 0.0)) * 1e6
                ym = p["yMatrix"].ravel() * 1e6
                zm = p["zMatrix"].ravel() * 1e6
                mons.append({
                    "name": short,
                    "full_name": ob.name,
                    "x": x,
                    "y": 0.5 * (ym[0] + ym[-1]),
                    "z": 0.5 * (zm[0] + zm[-1]),
                    "ymin": float(ym[0]),
                    "ymax": float(ym[-1]),
                    "zmin": float(zm[0]),
                    "zmax": float(zm[-1]),
                    "enabled": bool(p.get("enabled", 1)),
                    "placed": placed,
                    "obj": ob,
                })
        return mons

    def port_planes(self):
        """The ports, and the standalone mode expansion monitors (whatever their name, e.g.
        monitor_TE): planes where the field is projected on a stored mode, drawn as ports."""
        planes = [dict(pt, kind="port") for pt in self.ports]
        for mm in self.mode_monitors:
            if mm["placed"]:
                planes.append(dict(mm, kind="mode_monitor", direction=None))
        for i, pl in enumerate(planes):
            pl["index"] = i
        return planes

    def _extract_dft_monitors(self):
        mons = {}
        for ob in self.fsp.objects:
            if "monitorShape" in ob.props and not ob.name.startswith("::input") and not ob.name.startswith("::output") and not ob.name.startswith("::port"):
                short = ob.name.split("::")[-1]
                h5_grp = ob.props.get("HDF5DataGroup")
                if not h5_grp and short == "dft_xz_propagation":
                    h5_grp = "Monitor7"
                mons[short] = {"obj": ob, "h5_group": h5_grp}
        return mons

    def _extract_field_monitors(self):
        """
        Frequency-domain field monitors in y-z planes, other than the DFT monitors of the ports
        (e.g. yz_input, yz_taper_in, ... along a taper). They record the field at more places
        along the device, and are shown and plotted like ports.
        """
        port_dfts = {pt["dft_obj"].name for pt in self.ports if pt["dft_obj"] is not None}
        mons = []
        for ob in self.fsp.objects:
            p = ob.props
            if ob.name in port_dfts or p.get("monitorShape") != 4 or p.get("type") != 1 or "outputEx" not in p:
                continue

            def bounds(axis):
                v = p.get(axis + "GridBounds")
                return np.asarray(v, float).ravel() * 1e6 if isinstance(v, np.ndarray) and v.size else None

            xb, yb, zb = bounds("x"), bounds("y"), bounds("z")
            if xb is None or yb is None or zb is None or yb.size < 2 or zb.size < 2:
                continue  # never placed on the mesh (a disabled monitor)
            grp = p.get("HDF5DataGroup") or None
            in_fsp = "Ex" in ob.results
            in_h5 = bool(grp and self.h5 is not None and grp in self.h5)
            mons.append({
                "name": ob.name.split("::")[-1],
                "full_name": ob.name,
                "kind": "monitor",
                "x": float(xb[0]),
                "y": 0.5 * float(yb[0] + yb[-1]),
                "z": 0.5 * float(zb[0] + zb[-1]),
                "ymin": float(yb[0]),
                "ymax": float(yb[-1]),
                "zmin": float(zb[0]),
                "zmax": float(zb[-1]),
                "enabled": bool(p.get("enabled", 1)),
                "has_data": in_fsp or in_h5,
                "obj": ob,
                "h5_group": grp,
            })
        mons.sort(key=lambda m: m["x"])
        return mons

    # ---------- fields in y-z planes (ports and field monitors), from the .h5 or the .fsp ----------
    # Every port and monitor keeps its own list of frequencies: Lumerical spaces those of the ports
    # evenly in frequency, and those of the monitors (by default) evenly in wavelength, in the
    # other order. A field is therefore looked up by frequency, never by its position in the list.
    def plane_source(self, name):
        """Where the recorded field of a port or field monitor is: ("h5", group), ("fsp", object) or None.
        Fields stored in the .fsp are read one frequency at a time, never as a whole."""
        for pl in list(self.ports) + list(self.field_monitors):
            if pl["name"] != name:
                continue
            grp = pl.get("h5_group")
            if self.h5 is not None and grp and grp in self.h5 and self._h5_group_at(grp, pl.get("x")):
                return "h5", grp
            ob = pl.get("dft_obj") if "dft_obj" in pl else pl.get("obj")
            if ob is not None and "Ex" in ob.results:
                return "fsp", ob
            return None
        return None

    def _h5_group_at(self, grp, x_um, tol=0.5):
        """Whether the .h5 group lies at x (um): a group named only by its order (Monitor<n>) can
        belong to another plane, e.g. when a disabled port recorded nothing."""
        cache = self.__dict__.setdefault("_h5_group_x", {})
        if grp not in cache:
            try:
                g = self.h5[grp]
                x = float(np.ravel(g["x"][()])[0])
                big = max(float(np.max(np.abs(g[c][()]))) for c in "yz" if c in g) if any(c in g for c in "yz") else 1.0
                cache[grp] = x * 1e6 if big < 1e-2 else x  # metres or um
            except Exception:
                cache[grp] = None
        gx = cache[grp]
        return gx is None or x_um is None or abs(gx - x_um) <= tol

    def field_planes(self):
        """Names of the ports and field monitors with a recorded field, ordered along x."""
        planes = [pl for pl in list(self.ports) + list(self.field_monitors) if self.plane_source(pl["name"])]
        return [pl["name"] for pl in sorted(planes, key=lambda pl: pl["x"])]

    def plane_object(self, name):
        """The .fsp object of a port (its DFT monitor) or field monitor."""
        for pl in list(self.ports) + list(self.field_monitors):
            if pl["name"] == name:
                return pl.get("dft_obj") if "dft_obj" in pl else pl.get("obj")
        return None

    @staticmethod
    def object_freqs(ob):
        """The frequencies (Hz) an object recorded at, from its own 'f' result; None if it has none."""
        if ob is None or "f" not in ob.results:
            return None
        f = np.ravel(ob.results["f"]).real
        return f if f.size else None

    def plane_freqs(self, name):
        f = self.object_freqs(self.plane_object(name))
        return f if f is not None else self.get_frequencies_and_wavelengths()[0]

    def freq_index(self, f_own, k):
        """Index in the list f_own of the frequency nearest to the k-th frequency of the model."""
        freqs = self.get_frequencies_and_wavelengths()[0]
        return int(np.argmin(np.abs(np.asarray(f_own) - freqs[min(k, len(freqs) - 1)])))

    def plane_k(self, name, k):
        return self.freq_index(self.plane_freqs(name), k)

    def plane_wavelength(self, name, k):
        """The wavelength (nm) of the plane's own frequency that is used for the model's k-th one."""
        return C0 / self.plane_freqs(name)[self.plane_k(name, k)] * 1e9

    def plane_grid(self, name):
        """(x, y, z) of the field samples of a port / field monitor, in um."""
        kind, src = self.plane_source(name)
        if kind == "h5":  # exported in um, or by Lumerical in metres
            g = self.h5[src]
            x, y, z = (np.ravel(g[c][()]).astype(float) for c in "xyz")
            scale = 1e6 if max(np.max(np.abs(y)), np.max(np.abs(z))) < 1e-2 else 1.0
            return float(x[0]) * scale, y * scale, z * scale
        r = src.results
        return float(np.ravel(r["x"])[0]) * 1e6, np.ravel(r["y"]) * 1e6, np.ravel(r["z"]) * 1e6

    def plane_has(self, name, comp):
        kind, src = self.plane_source(name)
        return comp in (self.h5[src] if kind == "h5" else src.results)

    def _plane_field_own(self, name, comp, kk):
        """Complex field component of a plane at index kk of its own frequency list, as (Nz, Ny)."""
        kind, src = self.plane_source(name)
        if kind == "h5":
            return self.h5_field(src, comp, kk)[:, :, 0]
        return np.asarray(src.results.take_last(comp, kk))[0].T  # (1, Ny, Nz)

    def plane_field(self, name, comp, k):
        """Complex field component `comp` (Ex .. Hz) of a port / field monitor at the model's
        frequency k (the nearest of its own), as an (Nz, Ny) array."""
        return self._plane_field_own(name, comp, self.plane_k(name, k))

    def flux_unit(self, name):
        """Factor that turns Re of the integral of E x H* of the recorded fields of a plane (on its
        um grid, H as recorded) into the units of plane_power_spectrum. The fields stored in an .fsp
        are in SI on a grid in metres, and Lumerical's 'power' result and the source power are
        1/2 Re of that integral in W: 0.5e-12 / h_scale. The fields of an .h5 field file only give
        relative powers (the power reference is then a plane flux of the same fields): 1."""
        kind, _ = self.plane_source(name)
        return 0.5e-12 / self.h_scale(name) if kind == "fsp" else 1.0

    def _plane_power_own(self, name, kk):
        _, y, z = self.plane_grid(name)
        E = {c: self._plane_field_own(name, c, kk) for c in ("Ey", "Ez", "Hy", "Hz")}
        sx = np.real(E["Ey"] * np.conj(E["Hz"]) - E["Ez"] * np.conj(E["Hy"]))
        return float(TRAPZ(TRAPZ(sx, y, axis=1), z, axis=0)) * self.flux_unit(name)

    def plane_power(self, name, k):
        """Power through a port / field monitor plane at the model's frequency k: the 'power' result
        Lumerical stored with the monitor, else the Poynting flux of the stored fields; or None.
        (In the units of the stored fields: only ratios of powers are meaningful.)"""
        kind, src = self.plane_source(name)
        kk = self.plane_k(name, k)
        if kind == "fsp" and "power" in src.results:
            return float(np.ravel(src.results["power"])[kk].real)
        if not all(self.plane_has(name, c) for c in ("Ey", "Ez", "Hy", "Hz")):
            return None
        return self._plane_power_own(name, kk)

    SPECTRUM_POINTS = 126  # frequencies evaluated when a spectrum is computed from the fields

    def _own_indices(self, name):
        """Indices of the plane's own frequencies used for a spectrum (at most SPECTRUM_POINTS; the
        rest is interpolated, the spectra being smooth)."""
        n = len(self.plane_freqs(name))
        return np.arange(n) if n <= self.SPECTRUM_POINTS else np.unique(
            np.linspace(0, n - 1, self.SPECTRUM_POINTS).round().astype(int))

    def _on_model_freqs(self, f_own, values):
        """Values given at the frequencies f_own, interpolated to every frequency of the model."""
        freqs = self.get_frequencies_and_wavelengths()[0]
        f_own, values = np.asarray(f_own, float), np.asarray(values, float)
        if f_own.size == 1:
            return np.full(len(freqs), values[0])
        order = np.argsort(f_own)
        return np.interp(freqs, f_own[order], values[order])

    def source_power(self):
        """Power injected by the (enabled) source at every frequency of the model, as Lumerical's
        sourcepower: the stored P0 over f_vec. None if the project holds no source spectrum."""
        if getattr(self, "_source_power", False) is not False:
            return self._source_power
        self._source_power = None
        freqs, _, _ = self.get_frequencies_and_wavelengths()
        for ob in self.fsp.objects:
            r = ob.results
            if "P0" not in r or not ob.props.get("enabled", 1):
                continue
            p0 = np.ravel(r["P0"]).real
            fv = np.ravel(r["f_vec"]).real if "f_vec" in r else np.ravel(r.get("f", np.array([]))).real
            if p0.size == 0 or not np.all(np.isfinite(p0)) or not p0.any():
                continue
            if p0.size == 1 or fv.size != p0.size:
                self._source_power = np.full(len(freqs), float(p0[0]))
            else:
                order = np.argsort(fv)
                self._source_power = np.interp(freqs, fv[order], p0[order])
            shape = self._pulse_shape(r, freqs)
            if shape is not None:
                self._source_power = self._source_power * shape
            break
        return self._source_power

    @staticmethod
    def _pulse_shape(r, freqs):
        """|s(f)|^2 / |s(f_c)|^2 of the source pulse (its stored time signal), or None.
        The stored monitor powers are not normalised to the source spectrum, but P0 is the same
        at every frequency: the power injected at f is P0 scaled by the pulse spectrum. (Without
        this, the plane right at the source shows 7 % less power at the band edges than at the
        centre, which is just the pulse spectrum.)"""
        try:
            t = np.ravel(r["time"]).real
            sig = np.ravel(r["time_signal"])
            fc = float(np.ravel(r["f"]).real[0])
        except Exception:
            return None
        if t.size < 8 or t.size != sig.size or not np.all(np.isfinite(sig)) or not fc:
            return None
        dt = np.gradient(t)

        def spec(f):
            return np.abs(np.exp(2j * np.pi * np.outer(np.atleast_1d(f), t)) @ (sig * dt)) ** 2

        s_c = spec(fc)[0]
        if not s_c:
            return None
        shape = spec(np.asarray(freqs, float)) / s_c
        # a pulse that does not cover the band (or a signal saved too coarsely) is not used
        return shape if np.all(np.isfinite(shape)) and shape.min() > 0.05 and shape.max() < 1.5 else None

    def power_reference(self):
        """(spectrum, label, absolute) the plane powers are divided by: the source power, or, when
        the recorded fields are on another scale than the source power (the fields of an .h5 field
        file are normalised to the source spectrum, the stored P0 is not), the power through the
        first plane at or after the source (the injected power, less the tiny reflected part).
        None if neither is there."""
        if getattr(self, "_power_ref", False) is not False:
            return self._power_ref
        self._power_ref = None
        planes = self.field_planes()
        src = self.source_port()
        x_src = src["x"] if src else None
        first = next((n for n in planes if x_src is None or self.plane_grid(n)[0] >= x_src - 0.01), None)
        p_first = self.plane_power_spectrum(first) if first else None
        ps = self.source_power()
        if ps is not None:
            ratio = None
            if p_first is not None:
                with np.errstate(divide="ignore", invalid="ignore"):
                    ratio = np.nanmedian(np.abs(p_first / ps))
            if ratio is None or 1e-3 < ratio < 1e3:  # same scale: transmission = P / P_source
                self._power_ref = (ps, "P_source", True)
                return self._power_ref
        if p_first is not None and np.any(p_first):
            self._power_ref = (p_first, f"P({first})", False)
        return self._power_ref

    def source_port(self):
        return next((pt for pt in self.ports if pt.get("is_source") and pt["enabled"]), None)

    def plane_power_spectrum(self, name):
        """Power through a plane at every frequency of the model: the stored 'power' result, else
        the Poynting flux of the recorded fields (needs E and H). None if neither is there."""
        cache = self.__dict__.setdefault("_power_spectra", {})
        if name in cache:
            return cache[name]
        out = None
        src = self.plane_source(name)
        f_own = self.plane_freqs(name)
        if src and src[0] == "fsp" and "power" in src[1].results:
            pw = np.ravel(src[1].results["power"]).real
            if len(pw) == len(f_own):
                out = self._on_model_freqs(f_own, pw)
        elif src and all(self.plane_has(name, c) for c in ("Ey", "Ez", "Hy", "Hz")):
            ks = self._own_indices(name)
            out = self._on_model_freqs(f_own[ks], [self._plane_power_own(name, int(kk)) for kk in ks])
        cache[name] = out
        return out

    def plane_power_stored(self, name):
        """Whether the power of the plane is a result stored in the .fsp (else computed from E and H)."""
        src = self.plane_source(name)
        return bool(src and src[0] == "fsp" and "power" in src[1].results)

    def plane_transmission(self, name):
        """T of a plane at every frequency: P / P_source (|S_i1|^2 when all of it is in one mode), or
        P / P(first plane) when the fields have no absolute scale (see power_reference); or None."""
        pw, ref = self.plane_power_spectrum(name), self.power_reference()
        if pw is None or ref is None:
            return None
        return pw / np.where(ref[0] == 0, np.nan, ref[0])

    # ---------- expansion of the recorded field on the stored modes (as Lumerical's mode expansion) ----------
    def h_scale(self, name):
        """How many times larger the recorded H of a plane is than in SI units. Lumerical writes the H
        of its .h5 field files multiplied by Z0 (in the units of E). Told apart by the ratio of E to H:
        in SI it is Z0/n (about 100 to 377 ohm), multiplied by Z0 it is 1/n (0.25 to 1)."""
        cache = self.__dict__.setdefault("_h_scale", {})
        if name not in cache:
            kk = self._own_indices(name)[len(self._own_indices(name)) // 2]
            e = sum(np.sum(np.abs(self._plane_field_own(name, c, kk)) ** 2) for c in ("Ey", "Ez"))
            h = sum(np.sum(np.abs(self._plane_field_own(name, c, kk)) ** 2) for c in ("Hy", "Hz"))
            ratio = np.sqrt(e / h) if h else 1.0
            cache[name] = Z0 if ratio < 10 else 1.0
        return cache[name]

    def plane_mode_owners(self, name, tol=0.05):
        """The ports and mode expansion monitors whose stored modes the field of a plane can be
        expanded on: the port itself, and those at the same x (within tol um)."""
        x = self.plane_grid(name)[0]
        owners = [name] if any(pt["name"] == name and self.stored_modes(name) for pt in self.ports) else []
        for o in [pt["name"] for pt in self.ports] + [mm["name"] for mm in self.mode_monitors]:
            if o != name and o not in owners and self.stored_modes(o) and abs(self._owner_x(o) - x) <= tol:
                owners.append(o)
        return owners

    def plane_other_owners(self, name, tol=0.05):
        """The ports and mode expansion monitors with stored modes at ANOTHER x than the plane. The
        field of the plane can be expanded on their modes too, e.g. on the mode of the output port
        part-way along a taper. That is an overlap with the mode of another cross-section - how much
        of the field looks like that mode - not the power of an eigenmode of the plane itself."""
        same = set(self.plane_mode_owners(name, tol))
        names = [pt["name"] for pt in self.ports] + [mm["name"] for mm in self.mode_monitors]
        return [o for o in dict.fromkeys(names) if o != name and o not in same and self.stored_modes(o)]

    def _owner_x(self, owner):
        for pl in list(self.ports) + list(self.mode_monitors):
            if pl["name"] == owner:
                return pl["x"]
        return np.inf

    def plane_expansion(self, name, owner=None, mode=0):
        """Expansion of the field recorded in a plane on a stored mode (of the port itself, of a port /
        mode expansion monitor at the same x, or of one at another x: see plane_other_owners; the mode
        is interpolated onto the grid of the plane), as Lumerical's 'expansion for port monitor':
        dict with P_forward and P_backward, the power carried by the mode towards +x and towards -x,
        and T_forward, T_backward, those divided by the power reference (see power_reference), at
        every frequency of the model; mode_number, neff, owner. None if not possible.
        Also the complex amplitudes at the plane's own frequencies (ascending), f_own and a_forward,
        a_backward: scaled so that |a|^2 = T (or = P where there is no power reference); their phase
        is the phase of the mode in the recorded field (the arbitrary phase of the stored mode
        cancels in a ratio of two planes, see mode_phase)."""
        owner = owner or name
        key = (name, owner, mode)
        cache = self.__dict__.setdefault("_expansions", {})
        if key in cache:
            return cache[key]
        cache[key] = None
        if RegularGridInterpolator is None or not self.plane_source(name) or \
                not all(self.plane_has(name, c) for c in ("Ey", "Ez", "Hy", "Hz")):
            return None
        try:
            ym, zm, M, neff, _ = self.stored_mode(owner, mode)
        except Exception:
            return None
        _, y, z = self.plane_grid(name)

        def integ(F):
            return TRAPZ(TRAPZ(F, y, axis=1), z, axis=0)

        # the mode on the grid of the recorded field (zero outside the mode's own grid), in SI units
        Z, Y = np.meshgrid(z, y, indexing="ij")
        pts = np.stack([Z, Y], -1)
        Mi = {}
        for c in ("Ey", "Ez", "Hy", "Hz"):
            re = RegularGridInterpolator((zm, ym), M[c].real, bounds_error=False, fill_value=0.0)(pts)
            im = RegularGridInterpolator((zm, ym), M[c].imag, bounds_error=False, fill_value=0.0)(pts)
            Mi[c] = re + 1j * im
        mode_scale = self.mode_h_scale(owner, mode)
        Mi["Hy"], Mi["Hz"] = Mi["Hy"] / mode_scale, Mi["Hz"] / mode_scale
        mm = integ(Mi["Ey"] * np.conj(Mi["Hz"]) - Mi["Ez"] * np.conj(Mi["Hy"]))
        if not mm:
            return None
        if mm.real < 0:  # a mode stored for the -x direction: its +x twin has the transverse H reversed
            Mi["Hy"], Mi["Hz"], mm = -Mi["Hy"], -Mi["Hz"], -mm
        n_mode = 0.5 * mm.real  # power of the mode
        s = self.h_scale(name)
        unit = self.flux_unit(name)  # to the units of plane_power_spectrum
        f_own = self.plane_freqs(name)
        ks = self._own_indices(name)
        fwd, bwd, a_f, a_b = [], [], [], []
        for kk in ks:
            E = {c: self._plane_field_own(name, c, int(kk)) for c in ("Ey", "Ez", "Hy", "Hz")}
            E["Hy"], E["Hz"] = E["Hy"] / s, E["Hz"] / s
            A = integ(E["Ey"] * np.conj(Mi["Hz"]) - E["Ez"] * np.conj(Mi["Hy"]))   # (a + b) mm
            B = integ(np.conj(Mi["Ey"]) * E["Hz"] - np.conj(Mi["Ez"]) * E["Hy"])   # (a - b) mm*
            a = 0.5 * (A / mm + B / np.conj(mm))
            b = 0.5 * (A / mm - B / np.conj(mm))
            # in the units of plane_power_spectrum (see flux_unit)
            fwd.append(abs(a) ** 2 * n_mode * 2 * s * unit)
            bwd.append(abs(b) ** 2 * n_mode * 2 * s * unit)
            a_f.append(a)
            a_b.append(b)
        P_f, P_b = self._on_model_freqs(f_own[ks], fwd), self._on_model_freqs(f_own[ks], bwd)
        ref = self.power_reference()
        refs = np.where(ref[0] == 0, np.nan, ref[0]) if ref is not None else None
        # complex amplitudes at the plane's own frequencies, ascending, with |a|^2 = T (or P)
        f_k = np.asarray(f_own, float)[ks]
        up = np.argsort(f_k)
        scale = np.full(len(f_k), np.sqrt(n_mode * 2 * s * unit))
        if refs is not None:
            freqs = np.asarray(self.get_frequencies_and_wavelengths()[0], float)
            fo = np.argsort(freqs)
            scale = scale / np.sqrt(np.interp(f_k, freqs[fo], np.asarray(refs, float)[fo]))
        numbers = self.stored_modes(owner)
        cache[key] = {
            "P_forward": P_f, "P_backward": P_b,
            "T_forward": P_f / refs if refs is not None else None,
            "T_backward": P_b / refs if refs is not None else None,
            "mode_number": numbers[mode][0], "neff": neff, "owner": owner,
            "f_own": f_k[up], "a_forward": (np.asarray(a_f) * scale)[up],
            "a_backward": (np.asarray(a_b) * scale)[up],
        }
        return cache[key]

    def mode_h_scale(self, owner, mode=0):
        """As h_scale, for a stored mode (SI units in the projects seen so far)."""
        _, _, M, _, _ = self.stored_mode(owner, mode)
        e = sum(np.sum(np.abs(M[c]) ** 2) for c in ("Ey", "Ez"))
        h = sum(np.sum(np.abs(M[c]) ** 2) for c in ("Hy", "Hz"))
        return Z0 if h and np.sqrt(e / h) < 10 else 1.0

    # ---------- phase and group index of the modes between two planes ----------
    @staticmethod
    def _cut_y(poly, x):
        """The y intervals where the line x = const crosses a polygon [(x, y), ...] (um)."""
        ys = []
        for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
            if (x1 <= x < x2) or (x2 <= x < x1):
                ys.append(y1 + (x - x1) * (y2 - y1) / (x2 - x1))
        ys.sort()
        return [(ys[i], ys[i + 1]) for i in range(0, len(ys) - 1, 2)]

    def cross_section(self, x):
        """The structures cut by the plane x = const (um), background excluded: a sorted list of
        (material or name, zmin, zmax, ymin, ymax), one per piece."""
        out = []
        for st in self.structures:
            if st.get("is_background") or not st.get("enabled", True) or not st.get("xy_poly"):
                continue
            for y0, y1 in self._cut_y(list(st["xy_poly"]), x):
                out.append((st.get("material") or st.get("name"), round(st["zmin"], 4), round(st["zmax"], 4), y0, y1))
        return sorted(out)

    @staticmethod
    def _same_section(a, b, tol):
        return len(a) == len(b) and all(p[:3] == q[:3] and abs(p[3] - q[3]) <= tol and abs(p[4] - q[4]) <= tol
                                        for p, q in zip(a, b))

    def _eh_planes(self):
        """The y-z planes with recorded Ey, Ez, Hy and Hz, as (x, name), along x."""
        return sorted((float(self.plane_grid(n)[0]), n) for n in self.field_planes()
                      if all(self.plane_has(n, c) for c in ("Ey", "Ez", "Hy", "Hz")))

    def uniform_planes(self, owner, tol=0.01, step=0.05):
        """The two planes to measure the modes of `owner` (a port or mode expansion monitor) between:
        (plane_a, plane_b, uniform). The structures are cut at the x of owner and stepped outwards
        while the cross-section stays the same (every edge within tol um); of the planes with
        recorded E and H in that stretch, the two farthest apart (uniform True). With fewer than
        two there, the nearest plane on each side of owner (uniform False). None if there are no
        two planes."""
        planes = self._eh_planes()
        if len({x for x, _ in planes}) < 2:
            return None
        x0 = self._owner_x(owner)
        if not np.isfinite(x0):
            x0 = planes[len(planes) // 2][0]
        if self.structures:
            ref = self.cross_section(x0)
            lo_lim, hi_lim = planes[0][0] - step, planes[-1][0] + step
            xa = x0
            while xa - step >= lo_lim and self._same_section(self.cross_section(xa - step), ref, tol):
                xa -= step
            xb = x0
            while xb + step <= hi_lim and self._same_section(self.cross_section(xb + step), ref, tol):
                xb += step
            inside = [(x, n) for x, n in planes if xa - step <= x <= xb + step
                      and self._same_section(self.cross_section(x), ref, tol)]
            if len({x for x, _ in inside}) >= 2:
                return inside[0][1], inside[-1][1], True
        below = [p for p in planes if p[0] < x0 - 0.05]
        above = [p for p in planes if p[0] > x0 + 0.05]
        at = [p for p in planes if abs(p[0] - x0) <= 0.05]
        if below and above:
            return below[-1][1], above[0][1], False
        if below and at:
            return below[-1][1], at[0][1], False
        if above and at:
            return at[0][1], above[0][1], False
        first = planes[0]
        second = next(p for p in planes if p[0] > first[0])
        return first[1], second[1], False

    def uniform_between(self, x_a, x_b, tol=0.01, step=0.25):
        """Whether the structures have the same cross-section (every edge within tol um) from x_a to
        x_b (um), checked every step um; None if the model has no structures to check."""
        if not self.structures:
            return None
        x_a, x_b = sorted((float(x_a), float(x_b)))
        ref = self.cross_section(x_a)
        return all(self._same_section(self.cross_section(x), ref, tol)
                   for x in np.append(np.arange(x_a, x_b, step), x_b))

    def mode_character(self, owner, mode=0):
        """How TE-like a stored mode is: the share of E_y in |E_y|^2 + |E_z|^2 (1: E_y only)."""
        _, _, M, _, _ = self.stored_mode(owner, mode)
        ey, ez = (float(np.sum(np.abs(M[c]) ** 2)) for c in ("Ey", "Ez"))
        return ey / (ey + ez) if ey + ez else np.nan

    @staticmethod
    def _smooth_delay(f, z, t_max, n=4001):
        """The delay tau (s) that makes the phase of z(f) * exp(-i 2 pi f tau) change least from one
        frequency to the next, searched in [-t_max, t_max] and refined around the best value."""
        w = 2 * np.pi * np.asarray(f, float)
        u = np.nan_to_num(z / np.where(np.abs(z) == 0, np.nan, np.abs(z)))
        best, span = 0.0, t_max
        for _ in range(2):
            taus = np.linspace(best - span, best + span, n)
            rough = np.sum(np.abs(np.diff(u[None, :] * np.exp(-1j * np.outer(taus, w)), axis=1)) ** 2, axis=1)
            best = float(taus[int(np.argmin(rough))])
            span = 4 * (taus[1] - taus[0])
        return best

    def _complex_on(self, f_src, z, f_dst):
        """Complex values given at f_src at the frequencies f_dst: interpolated after taking out the
        delay that makes their phase smooth (the phase of a field turns fast with frequency)."""
        f_src, f_dst = np.asarray(f_src, float), np.asarray(f_dst, float)
        if f_src.shape == f_dst.shape and np.allclose(f_src, f_dst, rtol=1e-9, atol=0):
            return np.asarray(z)
        tau = self._smooth_delay(f_src, z, 40e-12, n=8001)
        d = z * np.exp(-2j * np.pi * f_src * tau)
        o = np.argsort(f_src)
        v = np.interp(f_dst, f_src[o], d.real[o]) + 1j * np.interp(f_dst, f_src[o], d.imag[o])
        return v * np.exp(2j * np.pi * f_dst * tau)

    def mode_phase(self, plane_a, plane_b, owner, mode=0):
        """The phase a stored mode of `owner` gains between two planes, from the expansion of the
        field in each: phi(omega) = arg[a(plane_b) / a(plane_a)], unwrapped. In a stretch of uniform
        cross-section, with the fields varying as exp(+i beta x) (Lumerical), phi = beta L + 2 pi m.
        The planes are taken in the order of x (plane_a the lower). Before unwrapping, the delay that
        makes the phase smoothest is taken out (and put back), so that a long section does not slip
        by 2 pi between two frequencies. Returns a dict: f (Hz, ascending), lam_nm, phi (rad),
        sign (+1 if phi grows with omega, as for exp(+i beta x)), L (m), x_a, x_b (um), plane_a,
        plane_b, T_a, T_b (|a|^2 at each plane), max_step (rad, the largest phase step left before
        unwrapping; near pi the unwrapping is unsafe), neff, lam_mode_nm, mode_number.
        The absolute phase holds an unknown 2 pi m, and n_eff of the FDTD grid differs a little from
        that of the mode solver, so n_eff is not recovered from it; its slope (n_g) is exact."""
        xa, xb = float(self.plane_grid(plane_a)[0]), float(self.plane_grid(plane_b)[0])
        if xb < xa:
            plane_a, plane_b, xa, xb = plane_b, plane_a, xb, xa
        L = (xb - xa) * 1e-6
        if L <= 0:
            raise ValueError(f"{plane_a} and {plane_b} are at the same x: choose two planes apart.")
        ea, eb = self.plane_expansion(plane_a, owner, mode), self.plane_expansion(plane_b, owner, mode)
        for e, p in ((ea, plane_a), (eb, plane_b)):
            if e is None:
                raise RuntimeError(f"The field in {p} could not be expanded on the modes of {owner} "
                                   "(it needs Ey, Ez, Hy, Hz in the plane, and scipy).")
        f = ea["f_own"]
        za = ea["a_forward"]
        zb = self._complex_on(eb["f_own"], eb["a_forward"], f)
        z = zb / np.where(np.abs(za) == 0, np.nan, za)
        w = 2 * np.pi * f
        tau = self._smooth_delay(f, z, 8.0 * L / C0)          # group indices up to 8
        rest = np.angle(z * np.exp(-1j * w * tau))
        phi = np.unwrap(rest) + w * tau
        max_step = float(np.nanmax(np.abs(np.diff(np.unwrap(rest))))) if len(rest) > 1 else 0.0
        sign = 1 if np.polyfit(w, phi, 1)[0] >= 0 else -1
        lam_nm = C0 / f * 1e9
        _, _, _, neff, lam_mode = self.stored_mode(owner, mode)
        return {"f": f, "lam_nm": lam_nm, "phi": phi, "sign": sign, "L": L, "x_a": xa, "x_b": xb,
                "plane_a": plane_a, "plane_b": plane_b, "T_a": np.abs(za) ** 2, "T_b": np.abs(zb) ** 2,
                "max_step": max_step, "neff": neff, "lam_mode_nm": lam_mode,
                "mode_number": ea["mode_number"]}

    def mode_group_index(self, plane_a, plane_b, owner, mode=0, lam_nm=None):
        """The group index of a stored mode of `owner` between two planes, from the phase it gains
        there (mode_phase): n_g = (c/L) d phi/d omega. A quadratic fit of phi(omega) gives the
        smooth n_g(lambda) and its value at lam_nm (default: the middle of the band); a straight
        line over the band gives the band average. In a stretch of uniform cross-section this is
        the group index of the mode; across a taper it is the average of the stretch. Returns the
        mode_phase dict with ng (fit, at every frequency), ng_raw (the derivative point by point:
        noisy, it shows the quality of the phase), ng_at, lam_at_nm, ng_band and phase_rms (rad,
        the phase left over by the quadratic fit)."""
        ph = self.mode_phase(plane_a, plane_b, owner, mode)
        f, L = ph["f"], ph["L"]
        w = 2 * np.pi * f
        psi = ph["sign"] * ph["phi"]
        lam_at = float(lam_nm) if lam_nm else float(C0 / (0.5 * (f.min() + f.max())) * 1e9)
        w0 = 2 * np.pi * C0 / (lam_at * 1e-9)
        c2 = np.polyfit(w - w0, psi, 2)
        slope = np.polyder(c2)
        ph.update(ng=np.polyval(slope, w - w0) * C0 / L, ng_raw=np.gradient(psi, w) * C0 / L,
                  ng_at=float(np.polyval(slope, 0.0) * C0 / L), lam_at_nm=lam_at,
                  ng_band=float(np.polyfit(w, psi, 1)[0] * C0 / L),
                  phase_rms=float(np.std(psi - np.polyval(c2, w - w0))))
        return ph

    def port_outgoing(self, port_name, mode=0):
        """Power (spectrum, model frequencies) leaving the device through a port in one of its stored
        modes: towards -x at a port that injects towards +x, and the other way; and the incident
        power (towards the device). (outgoing, incident, expansion) or None."""
        pt = next((p for p in self.ports if p["name"] == port_name), None)
        ex = self.plane_expansion(port_name, port_name, mode) if pt else None
        if ex is None:
            return None
        if pt["direction"] == "+":
            return ex["P_backward"], ex["P_forward"], ex
        return ex["P_forward"], ex["P_backward"], ex

    # ---------- other monitors: planes along the device (x-y, x-z), from the .h5 or the .fsp ----------
    FIELD_COMPONENTS = ("Ex", "Ey", "Ez", "Hx", "Hy", "Hz")

    def other_monitors(self):
        """2D frequency-domain monitors with a recorded field that are not among the y-z planes of
        the ports and field monitors: the x-y and x-z planes along the device (e.g. xz, xy_si), and a
        y-z plane that is not one of the field planes. The field is read from the .h5 field file when
        it holds the monitor, else from the .fsp itself (a project saved with its results keeps the
        monitor data there). List of dicts with name, obj, source ("h5" or "fsp"), group (the .h5
        group, or None), the axes of the plane (u, v) and the normal axis."""
        cache = self.__dict__.get("_other_monitors")
        if cache is not None:
            return cache
        taken = {pl["name"] for pl in list(self.ports) + list(self.field_monitors)}
        port_dfts = {pt["dft_obj"].name for pt in self.ports if pt["dft_obj"] is not None}
        out = []
        for ob in self.fsp.objects:
            if not ob.props.get("enabled", 1) or "monitorShape" not in ob.props or ob.name in port_dfts:
                continue
            name = ob.name.split("::")[-1]
            grp = ob.props.get("HDF5DataGroup") or None
            source, sizes = None, None
            if self.h5 is not None and grp and grp in self.h5:
                g = self.h5[grp]
                try:
                    sizes = {c: int(np.size(g[c])) for c in "xyz"}
                    source = "h5" if any(c in g for c in self.FIELD_COMPONENTS) else None
                except Exception:
                    sizes = None
            if source is None:
                r = ob.results
                # a frequency-domain field (a time monitor has no 'f', an index monitor no Ex .. Hz)
                if "f" in r and all(c in r for c in "xyz") and any(c in r for c in self.FIELD_COMPONENTS):
                    sizes = {c: int(np.size(r[c])) for c in "xyz"}
                    source = "fsp"
            if source is None or sizes is None:
                continue
            flat = [c for c in "xyz" if sizes[c] == 1]
            if len(flat) != 1:
                continue  # a point, a line or a volume
            if flat[0] == "x" and name in taken:
                continue  # already shown as one of the y-z field planes
            u, v = [c for c in "xyz" if c != flat[0]]
            out.append({"name": name, "obj": ob, "source": source, "group": grp if source == "h5" else None,
                        "normal": flat[0], "u": u, "v": v})
        self._other_monitors = out
        return out

    def monitor_has(self, mon, comp):
        """Whether an other_monitors() plane recorded the field component comp (Ex .. Hz)."""
        return comp in (self.h5[mon["group"]] if mon["source"] == "h5" else mon["obj"].results)

    def monitor_field(self, mon, comp, k):
        """Field component of an other_monitors() plane at the model's frequency k (the nearest of
        its own), as (N_v, N_u); and the wavelength (nm) used. A field stored in the .fsp is read at
        that one frequency only."""
        f_own = self.object_freqs(mon["obj"])
        kk = self.freq_index(f_own, k) if f_own is not None else 0
        if mon["source"] == "h5":
            a = self.h5_field(mon["group"], comp, kk)  # (z, y, x)
            a = {"x": a[:, :, 0], "y": a[:, 0, :], "z": a[0, :, :]}[mon["normal"]]  # (z, y), (z, x) or (y, x)
        else:
            a = np.asarray(mon["obj"].results.take_last(comp, kk))  # (x, y, z)
            a = {"x": a[0, :, :], "y": a[:, 0, :], "z": a[:, :, 0]}[mon["normal"]].T
        lam = C0 / f_own[kk] * 1e9 if f_own is not None else None
        return a, lam

    def monitor_grid(self, mon):
        """(u, v) coordinates of an other_monitors() plane, in um."""
        if mon["source"] == "h5":
            g = self.h5[mon["group"]]
            u, v = np.ravel(g[mon["u"]][()]).astype(float), np.ravel(g[mon["v"]][()]).astype(float)
            scale = 1e6 if max(np.max(np.abs(u)), np.max(np.abs(v))) < 1e-2 else 1.0
            return u * scale, v * scale
        r = mon["obj"].results  # SI units
        return np.ravel(r[mon["u"]]).real * 1e6, np.ravel(r[mon["v"]]).real * 1e6

    def monitor_position(self, mon):
        """Where an other_monitors() plane lies along its normal axis, in um."""
        if mon["source"] == "h5":
            at = float(np.ravel(self.h5[mon["group"]][mon["normal"]][()])[0])
            at = at * 1e6 if abs(at) < 1e-2 and at else at
        else:
            at = float(np.ravel(mon["obj"].results[mon["normal"]]).real[0]) * 1e6
        return 0.0 if abs(at) < 1e-9 else at  # not -4.5e-16

    def _extract_structures(self):
        """
        Extracts 2D/3D structure items from both Layer Builder objects (e.g. Ridge_SSC)
        and primitive/structure-group objects (tag 1000 rectangles/polygons).
        """
        items = []

        # 1. Layer Builder objects
        for ob in self.fsp.objects:
            if "numProcessLayers" not in ob.props:
                continue
            p = ob.props
            cx = float(p.get("x", 0.0)) * 1e6
            cy = float(p.get("y", 0.0)) * 1e6
            xspan = float(p.get("xSpan", 100e-6)) * 1e6
            yspan = float(p.get("ySpan", 50e-6)) * 1e6
            bx0, bx1 = cx - xspan / 2.0, cx + xspan / 2.0
            by0, by1 = cy - yspan / 2.0, cy + yspan / 2.0

            # Collect GDS polygons by layer string (e.g. "30:0", "510:0", "191:901")
            gds_polys = {}
            for i in range(p.get("GDSLayerCount", 0)):
                lay_num = p.get(f"GDSLayerNumber_{i}")
                cnt = p.get(f"GDSLayerObjectCount_{i}", 0)
                polys = []
                for j in range(cnt):
                    arr = p.get(f"GDSLayerObject_{i}_{j}")
                    if isinstance(arr, np.ndarray) and arr.ndim == 2 and arr.shape[1] == 2:
                        pts = [(float(x) * 1e6, float(y) * 1e6) for x, y in arr]
                        # Ignore degenerate 0-area polygons like (0,0)...(0,0)
                        xs = [pt[0] for pt in pts]
                        ys = [pt[1] for pt in pts]
                        if max(xs) - min(xs) > 1e-6 and max(ys) - min(ys) > 1e-6:
                            polys.append(pts)
                if lay_num and polys:
                    gds_polys[lay_num] = polys

            # A layer drawn as one polygon over the whole patterned area (a BOX or a cladding given as
            # a big rectangle in the GDS) is a background slab, not a waveguide pattern
            all_pts = [pt for polys in gds_polys.values() for poly in polys for pt in poly]

            def covers_all(polys):
                if len(polys) != 1 or not all_pts:
                    return False
                xs, ys = [pt[0] for pt in polys[0]], [pt[1] for pt in polys[0]]
                ax = max(pt[0] for pt in all_pts) - min(pt[0] for pt in all_pts)
                ay = max(pt[1] for pt in all_pts) - min(pt[1] for pt in all_pts)
                return max(xs) - min(xs) >= 0.9 * ax and max(ys) - min(ys) >= 0.9 * ay

            slab_colors = {
                "Si_Substrate": ("#2b303a", "#5c6470"),
                "BOX": ("#253342", "#4a6582"),
                "SiO2_under": ("#2c3e50", "#5d7b93"),
                "CLAD": ("#1f3347", "#486b8a"),
            }

            core_layers = 0  # each waveguide layer gets its own color (Si and InP must be told apart)

            # Process layers
            for i in range(p["numProcessLayers"]):
                k = f"{i}_process_layer"
                lname = p.get(k + "name", f"layer_{i}")
                z0 = float(p.get(k + "startPosition", 0.0)) * 1e6
                t = float(p.get(k + "thickness", 0.0)) * 1e6
                z1 = z0 + t
                bg_mat = p.get(k + "material") or "-"
                pat_mat = p.get(k + "patternMaterial") or ""
                pat_lay = p.get(k + "patternLayerName") or ""

                n_bg = None
                if bg_mat != "-":
                    try:
                        idx_arr = self.fsp.material_index(bg_mat)
                        if idx_arr is not None:
                            n_bg = float(idx_arr[0].real)
                    except Exception:
                        pass
                n_pat = None
                if pat_mat:
                    try:
                        idx_arr = self.fsp.material_index(pat_mat)
                        if idx_arr is not None:
                            n_pat = float(idx_arr[0].real)
                    except Exception:
                        pass

                if pat_lay and pat_lay in gds_polys:
                    # Patterned waveguide core or trench layer, or a slab drawn over the whole area
                    is_slab = covers_all(gds_polys[pat_lay])
                    is_core = not is_slab and (
                        "core" in lname.lower() or "sin" in lname.lower() or bool(n_pat and n_pat > 1.6))
                    if is_slab:
                        fill_c, edge_c = slab_colors.get(lname, ("#28303d", "#526075"))
                    elif is_core:
                        # red, gold, green, purple, teal, pink (blue is for trenches, slate for slabs)
                        fill_c, edge_c = LAYER_PALETTE[(0, 4, 2, 3, 5, 6)[core_layers % 6]]
                        core_layers += 1
                    else:
                        fill_c, edge_c = ("#3d7bd9", "#8fbfff")
                    for p_idx, poly in enumerate(gds_polys[pat_lay]):
                        xs = [pt[0] for pt in poly]
                        ys = [pt[1] for pt in poly]
                        items.append({
                            "name": f"{lname} ({pat_lay})" if len(gds_polys[pat_lay]) == 1 else f"{lname} ({pat_lay}) #{p_idx+1}",
                            "layer_name": lname,
                            "gds_layer": pat_lay,
                            "material": pat_mat,
                            "n": n_pat,
                            "is_background": is_slab,
                            "is_core": is_core,
                            "xy_poly": poly,
                            "xmin": min(xs),
                            "xmax": max(xs),
                            "ymin": min(ys),
                            "ymax": max(ys),
                            "zmin": min(z0, z1),
                            "zmax": max(z0, z1),
                            "fill": fill_c,
                            "edge": edge_c,
                        })
                elif bg_mat != "-":
                    # Background slab layer (Si_Substrate, BOX, SiO2_under, CLAD)
                    fill_c, edge_c = slab_colors.get(lname, ("#28303d", "#526075"))
                    items.append({
                        "name": lname,
                        "layer_name": lname,
                        "gds_layer": "",
                        "material": bg_mat,
                        "n": n_bg,
                        "is_background": True,
                        "is_core": False,
                        "xy_poly": [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)],
                        "xmin": bx0,
                        "xmax": bx1,
                        "ymin": by0,
                        "ymax": by1,
                        "zmin": min(z0, z1),
                        "zmax": max(z0, z1),
                        "fill": fill_c,
                        "edge": edge_c,
                    })

            # Also add any unreferenced GDS layers (like 191:901 oxide ridge outline) as a guide/ridge
            referenced = {
                p.get(f"{i}_process_layerpatternLayerName")
                for i in range(p["numProcessLayers"])
            }
            for lay_num, polys in gds_polys.items():
                if lay_num not in referenced:
                    for poly in polys:
                        xs = [pt[0] for pt in poly]
                        ys = [pt[1] for pt in poly]
                        items.append({
                            "name": f"GDS {lay_num}",
                            "layer_name": f"GDS {lay_num}",
                            "gds_layer": lay_num,
                            "material": "GDS Region",
                            "n": None,
                            "is_background": True,
                            "is_core": False,
                            "xy_poly": poly,
                            "xmin": min(xs),
                            "xmax": max(xs),
                            "ymin": min(ys),
                            "ymax": max(ys),
                            "zmin": 0.0,
                            "zmax": 0.37,
                            "fill": "#2d3b36",
                            "edge": "#588173",
                        })

        # 2. If no Layer Builder structures were found, decode tag-1000 primitive shapes
        if not items:
            raw_shapes = _decode_tag1000_shapes(self.fsp)
            core_idx = 0
            for sh in raw_shapes:
                if not sh["enabled"]:
                    continue
                name = sh["name"]
                span_y = sh["ymax"] - sh["ymin"]
                span_z = sh["zmax"] - sh["zmin"]
                is_bg = name.lower() in ("box", "bcb", "sio2_layer", "si substrate", "substrate") or (
                    span_y >= 20.0 and span_z >= 2.0
                )
                if is_bg:
                    fill_c, edge_c = ("#253342", "#4a6582")
                else:
                    fill_c, edge_c = LAYER_PALETTE[core_idx % len(LAYER_PALETTE)]
                    core_idx += 1
                # A shape uses a material of the database, or else its own index ("object defined
                # dielectric"); the index field is still stored, but unused, in the first case.
                material = sh.get("material")
                n_val = None
                if material:
                    try:
                        idx_arr = self.fsp.material_index(material)
                        if idx_arr is not None:
                            n_val = float(idx_arr[0].real)
                    except Exception:
                        pass
                else:
                    material = f"n={sh['index_str']}"
                    try:
                        n_val = float(sh["index_str"])
                    except Exception:
                        pass
                items.append({
                    "name": name,
                    "layer_name": name,
                    "gds_layer": "",
                    "material": material,
                    "n": n_val,
                    "is_background": is_bg,
                    "is_core": not is_bg,
                    "xy_poly": sh["xy_poly"],
                    "xmin": sh["xmin"],
                    "xmax": sh["xmax"],
                    "ymin": sh["ymin"],
                    "ymax": sh["ymax"],
                    "zmin": sh["zmin"],
                    "zmax": sh["zmax"],
                    "fill": fill_c,
                    "edge": edge_c,
                })

        return items

    # ------------------------------------------------------------------
    # Results & Plotting Data Methods (from fsp_plots.py & fsp_reader.py)
    # ------------------------------------------------------------------
    def get_frequencies_and_wavelengths(self):
        """Returns (freqs_hz, wavelengths_nm, center_idx) from DFT monitor or FDTD settings."""
        if getattr(self, "_freqs", None) is None:
            self._freqs = self._find_frequencies()
        return self._freqs

    def _find_frequencies(self):
        for pt in self.ports:
            dft = pt.get("dft_obj")
            if dft is not None and "f" in dft.results:
                freqs = dft.results["f"].ravel()
                lam = C0 / freqs * 1e9
                kc = int(np.argmin(np.abs(lam - 1310.0)))
                return freqs, lam, kc
        for mon_info in self.dft_monitors.values():
            ob = mon_info["obj"]
            if "f" in ob.results:
                freqs = ob.results["f"].ravel()
                lam = C0 / freqs * 1e9
                kc = int(np.argmin(np.abs(lam - 1310.0)))
                return freqs, lam, kc
            fr = ob.props.get("frequency")
            if isinstance(fr, np.ndarray) and fr.size > 0:
                freqs = fr.ravel()
                lam = C0 / freqs * 1e9
                kc = int(np.argmin(np.abs(lam - 1310.0)))
                return freqs, lam, kc
        try:
            fd = self.fsp.get("::model::FDTD").props
            f1, f2 = fd["fStart"], fd["fEnd"]
            freqs = np.linspace(f1, f2, 5)
            lam = C0 / freqs * 1e9
            kc = int(np.argmin(np.abs(lam - 1310.0)))
            return freqs, lam, kc
        except Exception:
            freqs = np.array([C0 / 1310e-9])
            return freqs, np.array([1310.0]), 0

    def _mode_object(self, name):
        """The object holding the stored modes of a port or mode expansion monitor, or None."""
        for pt in self.ports:
            if pt["name"] == name:
                return pt["mode_exp_obj"]
        for mm in self.mode_monitors:
            if mm["name"] == name:
                return mm["obj"]
        try:
            return self.fsp.get(f"::{name} Mode Expansion Monitor")
        except Exception:
            return None

    def _mode_layout(self, p):
        """[(index of E, index of H)] of the stored modes, and the index of the refractive index, from
        the names of the stored data: E1, H1, E2, H2, ..., index (or E, H, index)."""
        e, h, idx_n = {}, {}, None
        for i in range(int(p.get("dataCount", 3))):
            nm = str(p.get(f"dataEHnName{i}", ""))
            if nm == "index":
                idx_n = i
            elif nm[:1] in ("E", "H"):
                (e if nm[0] == "E" else h).setdefault(nm[1:] or "1", i)
        pairs = [(e[k], h[k]) for k in e if k in h]
        return pairs or [(0, 1)], (2 if idx_n is None else idx_n)

    def stored_modes(self, name):
        """The modes stored with a port or mode expansion monitor: [(mode number, n_eff)], in the
        stored order; [] if it has none (not calculated, or not saved)."""
        ob = self._mode_object(name)
        if ob is None or "yMatrix" not in ob.props or "freqEHnx0" not in ob.props:
            return []
        p = ob.props
        pairs, _ = self._mode_layout(p)
        numbers = np.ravel(p.get("modeNumbers", np.arange(1, len(pairs) + 1))).astype(int)
        neffs = np.ravel(p.get("neff", np.array([])))
        return [(int(numbers[i]) if i < numbers.size else i + 1, float(neffs[i].real) if i < neffs.size else None)
                for i in range(len(pairs))]

    def stored_mode(self, port_or_mon_name, mode=0):
        """
        The cross-section refractive index n(z, y) and the fields Ex..Hz(z, y) of a stored mode
        (mode: its place among the stored modes, 0 = the first) of a port or mode expansion
        monitor, from `::<port> Mode Expansion Monitor` or the monitor itself.
        Returns (y, z, M, neff, mode wavelength in nm).
        """
        target_ob = self._mode_object(port_or_mon_name)
        p = target_ob.props if target_ob is not None else {}
        if "yMatrix" not in p or "freqEHnx0" not in p:
            raise RuntimeError(f"'{port_or_mon_name}' has no stored mode: its mode was not calculated or not saved "
                               "in this project (a project saved before running, or a disabled port / monitor).")
        y = p["yMatrix"].ravel() * 1e6
        z = p["zMatrix"].ravel() * 1e6
        pairs, idx_n = self._mode_layout(p)
        idx_e, idx_h = pairs[min(mode, len(pairs) - 1)]
        g = lambda c, i: p[f"freqEHn{c}{i}"][0, :, :, 0].T  # shape (Nz, Ny)
        M = {f"E{c}": g(c, idx_e) for c in "xyz"} | {f"H{c}": g(c, idx_h) for c in "xyz"}
        M["n"] = np.abs(g("x", idx_n).real)
        modes = self.stored_modes(port_or_mon_name)
        neff = modes[min(mode, len(modes) - 1)][1] if modes else None
        mode_freq = p.get("modeFrequency")
        mode_lam_nm = (C0 / mode_freq * 1e9) if mode_freq else None
        return y, z, M, neff, mode_lam_nm

    H5_WHOLE_BYTES = 512 << 20   # a field component up to this size is read whole, once
    H5_CACHE_BYTES = 512 << 20   # field components kept in memory (least recently used dropped)

    def h5_field(self, mon_group, comp, k):
        """Reads complex field component `comp` at frequency index `k` from H5 group `mon_group`.
        Lumerical stores real and imaginary parts side by side in the last axis, and compresses
        blocks that hold every frequency: reading one frequency unpacks the whole component.
        So a component is read whole once and kept (spectra then need no further reading);
        only one too large for that is read frequency by frequency."""
        if self.h5 is None or mon_group not in self.h5:
            raise KeyError(f"HDF5 group '{mon_group}' not available (open the matching .h5 file).")
        a = self.h5[mon_group][comp]
        if a.size * a.dtype.itemsize > self.H5_WHOLE_BYTES or a.shape[-1] % 2:
            pair = a[..., 2 * k:2 * k + 2]
            return pair[..., 0] + 1j * pair[..., 1]
        cache = self.__dict__.setdefault("_h5_cache", collections.OrderedDict())
        key = (self.h5_path, mon_group, comp)
        arr = cache.get(key)
        if arr is None:
            data = np.ascontiguousarray(a[()])
            ctype = np.complex64 if data.dtype == np.float32 else np.complex128
            arr = data.astype(np.float64 if ctype == np.complex128 else np.float32, copy=False).view(ctype)
            cache[key] = arr
            while len(cache) > 1 and sum(v.nbytes for v in cache.values()) > self.H5_CACHE_BYTES:
                cache.popitem(last=False)
        else:
            cache.move_to_end(key)
        return arr[..., k]
