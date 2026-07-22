"""
beam.py
Rectangular reinforced concrete beam design to SANS 10100-1:2000.

Designs the beam for:
  - Bending (Cl 4.3.3.4) : singly or doubly reinforced
  - Shear   (Cl 4.3.4)   : concrete capacity vc + stirrup design
  - Torsion (Cl 4.3.5)   : torsional stress, stirrups, longitudinal steel

Units: the user enters mm, MPa, kNm and kN.
Inside the calculations everything is converted to N and mm.
"""

import json
import math


class Beam:
    """A rectangular RC beam that designs itself to SANS 10100-1."""

    def __init__(beam, b, h, cover, fcu, fy, fyv, M, V, T,
                 bar_dia=20, stirrup_dia=10):
        beam.b = float(b)                    # width (mm)
        beam.h = float(h)                    # overall depth (mm)
        beam.cover = float(cover)            # cover to stirrups (mm)
        beam.fcu = float(fcu)                # concrete strength (MPa)
        beam.fy = float(fy)                  # main steel strength (MPa)
        beam.fyv = float(fyv)                # stirrup steel strength (MPa)
        beam.M = float(M)                    # ultimate moment (kNm)
        beam.V = float(V)                    # ultimate shear (kN)
        beam.T = float(T)                    # ultimate torsion (kNm)
        beam.bar_dia = float(bar_dia)        # main bar diameter (mm)
        beam.stirrup_dia = float(stirrup_dia)  # stirrup diameter (mm)
        beam.As_tension = None               # filled in by design_bending

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def effective_depth(beam):
        """d = h - cover - stirrup - half the main bar (mm)"""
        return beam.h - beam.cover - beam.stirrup_dia - beam.bar_dia / 2

    def describe(beam):
        return (f"Beam {beam.b} x {beam.h} mm | fcu = {beam.fcu} MPa\n"
                f"M = {beam.M} kNm, V = {beam.V} kN, T = {beam.T} kNm")

    # ------------------------------------------------------------------
    # Bending design - SANS 10100-1 Cl 4.3.3.4
    # ------------------------------------------------------------------
    def design_bending(beam):
        results = {}

        d = beam.effective_depth()
        results["d (mm)"] = round(d, 1)

        # K = M / (b * d^2 * fcu)   (M converted from kNm to Nmm)
        M_Nmm = beam.M * 1e6
        K = M_Nmm / (beam.b * d ** 2 * beam.fcu)
        K_lim = 0.156  # limit for no moment redistribution
        results["K"] = round(K, 4)
        results["K limit"] = K_lim

        # Minimum steel = 0.13% of b*h (Table 23, high yield steel)
        As_min = 0.0013 * beam.b * beam.h

        if K <= K_lim:
            # Singly reinforced
            z = d * (0.5 + math.sqrt(0.25 - K / 0.9))
            z = min(z, 0.95 * d)  # lever arm capped at 0.95d
            As = M_Nmm / (0.87 * beam.fy * z)
            As = max(As, As_min)  # never less than minimum steel

            beam.As_tension = As  # saved for the shear calculation

            results["case"] = "Singly reinforced"
            results["z (mm)"] = round(z, 1)
            results["As tension (mm2)"] = round(As, 0)
            results["As minimum (mm2)"] = round(As_min, 0)
            results["status"] = "OK"
        else:
            # Doubly reinforced (concrete alone is not enough)
            d2 = beam.cover + beam.stirrup_dia + beam.bar_dia / 2
            z = d * (0.5 + math.sqrt(0.25 - K_lim / 0.9))
            z = min(z, 0.95 * d)
            As_comp = ((K - K_lim) * beam.fcu * beam.b * d ** 2 /
                       (0.87 * beam.fy * (d - d2)))
            As = (K_lim * beam.fcu * beam.b * d ** 2 /
                  (0.87 * beam.fy * z)) + As_comp
            As = max(As, As_min)

            beam.As_tension = As  # saved for the shear calculation

            results["case"] = "Doubly reinforced"
            results["z (mm)"] = round(z, 1)
            results["As compression (mm2)"] = round(As_comp, 0)
            results["As tension (mm2)"] = round(As, 0)
            results["status"] = "OK - compression steel needed"

        return results

    # ------------------------------------------------------------------
    # Shear design - SANS 10100-1 Cl 4.3.4
    # ------------------------------------------------------------------
    def design_shear(beam):
        results = {}

        d = beam.effective_depth()

        # Applied shear stress v = V / (b * d)   (V converted kN to N)
        v = beam.V * 1e3 / (beam.b * d)
        results["v applied (MPa)"] = round(v, 3)

        # Maximum allowed shear stress
        v_max = min(0.75 * math.sqrt(beam.fcu), 4.75)
        results["v max (MPa)"] = round(v_max, 3)
        if v > v_max:
            results["status"] = "FAIL - section too small for shear"
            return results

        # Bending must run first because vc needs the tension steel
        if beam.As_tension is None:
            beam.design_bending()

        # Concrete shear capacity vc (Table 6 formula, with its limits)
        steel_pct = min(100 * beam.As_tension / (beam.b * d), 3.0)
        depth_term = max(400 / d, 1.0) ** 0.25
        fcu_term = (min(beam.fcu, 40) / 25) ** (1 / 3)
        vc = 0.79 / 1.4 * steel_pct ** (1 / 3) * depth_term * fcu_term
        results["vc (MPa)"] = round(vc, 3)

        # Stirrups: nominal or designed
        if v <= vc + 0.4:
            Asv_sv = 0.4 * beam.b / (0.87 * beam.fyv)
            results["stirrups"] = "Nominal stirrups"
        else:
            Asv_sv = beam.b * (v - vc) / (0.87 * beam.fyv)
            results["stirrups"] = "Designed stirrups"
        results["Asv/sv (mm2/mm)"] = round(Asv_sv, 4)

        # Spacing for a 2-leg stirrup, capped at 0.75d
        # Bar prefix: Y = high-yield (fyv >= 450), R = mild round steel
        prefix = "Y" if beam.fyv >= 450 else "R"
        Asv = 2 * math.pi * beam.stirrup_dia ** 2 / 4
        spacing = min(Asv / Asv_sv, 0.75 * d)
        stirrup_name = prefix + str(int(beam.stirrup_dia))
        results["stirrup spacing " + stirrup_name + " 2-leg (mm)"] = round(
            spacing, 0)
        results["status"] = "OK"

        return results

    # ------------------------------------------------------------------
    # Torsion design - SANS 10100-1 Cl 4.3.5
    # ------------------------------------------------------------------
    def design_torsion(beam):
        results = {}

        d = beam.effective_depth()
        hmin = min(beam.b, beam.h)
        hmax = max(beam.b, beam.h)

        # Torsional shear stress for a rectangle
        vt = 2 * beam.T * 1e6 / (hmin ** 2 * (hmax - hmin / 3))
        results["vt (MPa)"] = round(vt, 3)

        # Check combined shear + torsion against the maximum
        v = beam.V * 1e3 / (beam.b * d)
        vtu = min(0.75 * math.sqrt(beam.fcu), 4.75)
        results["v + vt (MPa)"] = round(v + vt, 3)
        results["vtu (MPa)"] = round(vtu, 3)
        if v + vt > vtu:
            results["status"] = "FAIL - section too small for shear + torsion"
            return results

        # Below this threshold torsion can be ignored
        vt_min = min(0.067 * math.sqrt(beam.fcu), 0.4)
        results["vt min (MPa)"] = round(vt_min, 3)
        if vt <= vt_min:
            results["status"] = "OK - torsion small, no torsion steel needed"
            return results

        # Stirrup centre-line dimensions
        x1 = beam.b - 2 * beam.cover - beam.stirrup_dia
        y1 = beam.h - 2 * beam.cover - beam.stirrup_dia

        # Small sections get a reduced limit
        if y1 < 550 and vt > vtu * y1 / 550:
            results["status"] = "FAIL - vt too high for this small section"
            return results

        # Closed torsion stirrups and extra longitudinal steel
        Asv_sv = beam.T * 1e6 / (0.8 * x1 * y1 * 0.87 * beam.fyv)
        As_long = Asv_sv * beam.fyv / beam.fy * (x1 + y1)
        spacing_max = min(x1, y1 / 2, 200)

        results["torsion Asv/sv (mm2/mm)"] = round(Asv_sv, 4)
        results["extra longitudinal As (mm2)"] = round(As_long, 0)
        results["max stirrup spacing (mm)"] = round(spacing_max, 0)
        results["status"] = "OK - add torsion steel to shear steel"

        return results

    # ------------------------------------------------------------------
    # Run all three designs
    # ------------------------------------------------------------------
    def design_all(beam):
        return {
            "BENDING": beam.design_bending(),
            "SHEAR": beam.design_shear(),
            "TORSION": beam.design_torsion(),
        }

    # ------------------------------------------------------------------
    # Save / load
    # ------------------------------------------------------------------
    def save(beam, filename):
        """Write the beam inputs to a JSON file."""
        data = {
            "b": beam.b, "h": beam.h, "cover": beam.cover,
            "fcu": beam.fcu, "fy": beam.fy, "fyv": beam.fyv,
            "M": beam.M, "V": beam.V, "T": beam.T,
            "bar_dia": beam.bar_dia, "stirrup_dia": beam.stirrup_dia,
        }
        with open(filename, "w") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls, filename):
        """Read a JSON file and build a new beam from it."""
        with open(filename) as f:
            data = json.load(f)
        return cls(**data)


# ----------------------------------------------------------------------
# Worked example - runs only when you run this file directly
# ----------------------------------------------------------------------
if __name__ == "__main__":
    test = Beam(b=300, h=500, cover=30, fcu=30, fy=450, fyv=250,
                M=150, V=120, T=10)
    print(test.describe())
    for heading, table in test.design_all().items():
        print("\n--- " + heading + " ---")
        for label, value in table.items():
            print(" ", label, "=", value)
