
.SUBCKT cell_1rw bl br wl vdd gnd
* AD/AS/PD/PS are measured from gds_lib/cell_1rw.gds, for a cell inside an
* array. The gnd and vdd diffusions are shared with the neighbouring column,
* so each cell carries half of them. Check: tests/check_cell_1rw_junctions.py

* Inverter 1
MM0 Q_bar Q gnd gnd NMOS_VTG W=205.00n L=50n AD=0.021525p AS=0.01435p PD=620n PS=345n
MM4 Q_bar Q vdd vdd PMOS_VTG W=90n L=50n AD=0.00945p AS=0.0063p PD=390n PS=230n

* Inverer 2
MM1 Q Q_bar gnd gnd NMOS_VTG W=205.00n L=50n AD=0.021525p AS=0.01435p PD=620n PS=345n
MM5 Q Q_bar vdd vdd PMOS_VTG W=90n L=50n AD=0.00945p AS=0.0063p PD=390n PS=230n

* Access transistors
MM3 bl wl Q gnd NMOS_VTG W=135.00n L=50n AD=0.014175p AS=0.014175p PD=480n PS=480n
MM2 br wl Q_bar gnd NMOS_VTG W=135.00n L=50n AD=0.014175p AS=0.014175p PD=480n PS=480n
.ENDS cell_1rw

