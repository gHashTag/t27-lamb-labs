# B-ESTIMATE variant: AX7203 pin mapping (committed evidence evidence/ax7203_build/ax7203_attn.xdc:
# led0=B13, led1=C13, LVCMOS33) applied to ternary_mac_demo_top ports. ESTIMATE only.
set_property -dict { PACKAGE_PIN B13 IOSTANDARD LVCMOS33 } [get_ports led_r23]
set_property -dict { PACKAGE_PIN C13 IOSTANDARD LVCMOS33 } [get_ports led_t23]
