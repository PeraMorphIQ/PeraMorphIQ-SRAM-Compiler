#!/usr/bin/env python3
# Copyright (c) 2026 PeraMorphIQ
# SPDX-License-Identifier: BSD-3-Clause
"""Check the FreePDK45 cell_1rw netlist against its GDS.

    pip install klayout
    python3 tests/check_cell_1rw_junctions.py [cell_1rw.sp]

1. Layout versus netlist of the single cell: devices, W, L, connectivity.
2. AD/AS/PD/PS of the centre cell of a 3x3 array (the gnd and vdd diffusions
   are shared between columns) against the values in the netlist.

Uses KLayout's extraction and netlist-compare engine with the layer
definitions of tech/freepdk45.lylvs. It is not a run of that deck, and it does
not cover a full macro. Exits non-zero on any mismatch.
"""
import os
import re
import sys

import klayout.db as kdb

TECH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "..", "OpenRAM", "technology", "freepdk45")
GDS = os.path.join(TECH, "gds_lib", "cell_1rw.gds")
SP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(TECH, "sp_lib", "cell_1rw.sp")
PARAMS = ("AD", "AS", "PD", "PS")
SUFFIX = {"": 1.0, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}


def extract(layout, top):
    l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(layout, top, []))
    layer = {}
    for name, num in dict(active=1, pwell=2, nwell=3, nplus=4, pplus=5, vtg=6,
                          vth=7, thkox=8, poly=9, cont=10, m1=11, via1=12,
                          m2=13).items():
        layer[name] = l2n.make_layer(layout.layer(num, 0), name)
    g = layer
    pactive = g["active"] & g["nwell"] & g["pplus"]
    nactive = g["active"] & g["pwell"] & g["nplus"]
    ntie = g["active"] & g["nwell"] & g["nplus"]
    ptie = g["active"] & g["pwell"] & g["pplus"]
    pgate, ngate = pactive & g["poly"], nactive & g["poly"]
    psd, nsd = pactive - pgate, nactive - ngate
    gv_p = (pgate & g["vtg"]) - g["vth"] - g["thkox"]
    gv_n = (ngate & g["vtg"]) - g["vth"] - g["thkox"]
    for region, name in ((psd, "psd"), (nsd, "nsd"), (ntie, "ntie"), (ptie, "ptie")):
        l2n.register(region, name)
    for cls, sd, gate, well in (("PMOS_VTG", psd, gv_p, g["nwell"]),
                                ("NMOS_VTG", nsd, gv_n, g["pwell"])):
        l2n.extract_devices(kdb.DeviceExtractorMOS4Transistor(cls),
                            dict(SD=sd, G=gate, tS=sd, tD=sd, tG=g["poly"], W=well))
    for r in (g["poly"], g["cont"], g["m1"], g["via1"], g["m2"], psd, nsd,
              g["nwell"], g["pwell"], ntie, ptie):
        l2n.connect(r)
    for a, b in ((g["nwell"], ntie), (g["pwell"], ptie), (g["cont"], ntie),
                 (g["cont"], ptie), (psd, g["cont"]), (nsd, g["cont"]),
                 (g["poly"], g["cont"]), (g["cont"], g["m1"]),
                 (g["m1"], g["via1"]), (g["via1"], g["m2"])):
        l2n.connect(a, b)
    l2n.extract_netlist()
    return l2n


def netlist_params(path):
    """name -> (W nm, {AD.. in um^2 / um})"""
    out = {}
    for line in open(path):
        if not line.upper().startswith("MM"):
            continue
        vals = {k.upper(): float(v) * SUFFIX[s.lower()] for k, v, s in
                re.findall(r"(\w+)=([\d.eE+-]+)([unpfUNPF]?)", line)}
        geo = {k: vals[k] * (1e12 if k[0] == "A" else 1e6)
               for k in PARAMS if k in vals}
        out[line.split()[0]] = (round(vals["W"] * 1e9), geo)
    return out


ok = True
layout = kdb.Layout()
layout.read(GDS)
cell = layout.cell("cell_1rw")

# 1. layout versus netlist, single cell
l2n = extract(layout, cell)
ref = kdb.Netlist()
ref.read(SP, kdb.NetlistSpiceReader())
lay = l2n.netlist()
for n in (ref, lay):
    n.simplify()
match = kdb.NetlistComparer().compare(lay, ref)
for n, label in ((lay, "layout"), (ref, "netlist")):
    count = sum(1 for c in n.each_circuit() for _ in c.each_device())
    print("%-8s devices: %d" % (label, count))
print("layout versus netlist:", "MATCH" if match else "MISMATCH")
ok &= match

# 2. junction geometry of the centre cell of a 3x3 array
box = kdb.Region(cell.begin_shapes_rec(layout.layer(239, 0))).bbox()
W, H = box.width(), box.height()
top = layout.create_cell("array_3x3")
for row in range(3):
    for col in range(3):
        if row % 2:  # odd rows are mirrored about x, as in base_array
            t = kdb.Trans(kdb.Trans.M0, col * W - box.left, (row + 1) * H + box.bottom)
        else:
            t = kdb.Trans(kdb.Trans.R0, col * W - box.left, row * H - box.bottom)
        top.insert(kdb.CellInstArray(cell.cell_index(), t))
layout.flatten(top.cell_index(), -1, True)
arr = extract(layout, top)
centre = kdb.DBox(W * layout.dbu, H * layout.dbu, 2 * W * layout.dbu, 2 * H * layout.dbu)
measured = {}
for circuit in arr.netlist().each_circuit():
    for dev in circuit.each_device():
        d = dev.trans.disp
        if centre.contains(kdb.DPoint(d.x, d.y)):
            v = {k: dev.parameter(k) for k in PARAMS}
            # drain and source are interchangeable in the layout: order by area
            term = sorted(((v["AD"], v["PD"]), (v["AS"], v["PS"])), reverse=True)
            measured.setdefault(round(dev.parameter("W") * 1000), []).append(term)
print("devices in the centre cell:", sum(map(len, measured.values())))
ok &= sum(map(len, measured.values())) == 6

for name, (width, geo) in sorted(netlist_params(SP).items()):
    terms = measured.get(width, [])
    print("%s W=%dn layout: %s" % (name, width, "; ".join(
        "D/S area %.6f um^2, perimeter %.3f um | %.6f um^2, %.3f um" % (a + b)
        for a, b in terms[:1])))
    if len(geo) < 4:
        print("   netlist: no AD/AS/PD/PS")
        ok = False
        continue
    net = sorted(((geo["AD"], geo["PD"]), (geo["AS"], geo["PS"])), reverse=True)
    same = len(terms) == 2 and all(
        abs(x - y) < 1e-5 for t in terms for p, q in zip(t, net) for x, y in zip(p, q))
    print("   netlist:", "same" if same else "DIFFERENT %s" % net)
    ok &= same

print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(not ok)
