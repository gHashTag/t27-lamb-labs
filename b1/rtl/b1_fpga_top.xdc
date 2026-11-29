# XDC for B1FpgaTop on ALINX AX7203 (Artix-7 XC7A200T-2, XC7A200TFBG484-2)
#
# Pin assignments from prjxray-db/artix7/xc7a200tfbg484-2/package_pins.csv
# Using regular IO pins only (no clock-capable, no DQS, no ADC pins).

# Clock - single-ended input on regular IO pin (bank 16, T2 group)
set_property PACKAGE_PIN A20 [get_ports clk]
set_property IOSTANDARD LVCMOS33 [get_ports clk]
create_clock -period 20.0 -name clk [get_ports clk]

# Reset - active low
set_property PACKAGE_PIN B22 [get_ports rst_n]
set_property IOSTANDARD LVCMOS33 [get_ports rst_n]

# LEDs - 8 regular IO pins from bank 16 T2/T3 groups
set_property PACKAGE_PIN C22 [get_ports {led[0]}]
set_property PACKAGE_PIN D20 [get_ports {led[1]}]
set_property PACKAGE_PIN D21 [get_ports {led[2]}]
set_property PACKAGE_PIN D22 [get_ports {led[3]}]
set_property PACKAGE_PIN E21 [get_ports {led[4]}]
set_property PACKAGE_PIN E22 [get_ports {led[5]}]
set_property PACKAGE_PIN G21 [get_ports {led[6]}]
set_property PACKAGE_PIN G22 [get_ports {led[7]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[0]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[1]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[2]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[3]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[4]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[5]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[6]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[7]}]

# Ready LED
set_property PACKAGE_PIN AA9 [get_ports led_ready]
set_property IOSTANDARD LVCMOS33 [get_ports led_ready]
