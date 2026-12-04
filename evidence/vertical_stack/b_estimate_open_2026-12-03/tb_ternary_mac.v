// B-ESTIMATE functional sim: ternary_mac_top (evidence/codesign/ternary_mac_synth.v, c6d50bb1...)
`timescale 1ns/1ps
module tb_ternary_mac;
  reg clk=0, rst_n=0, en=1;
  reg signed [7:0] a=0;
  reg [1:0] w_code=2'b01;
  reg signed [31:0] acc_in=0;
  wire signed [31:0] acc_out;
  integer errors=0;
  ternary_mac_top dut(.clk(clk),.rst_n(rst_n),.en(en),.a(a),.w_code(w_code),.acc_in(acc_in),.acc_out(acc_out));
  always #5 clk = ~clk;
  task chk(input signed [31:0] exp);
    begin
      if (acc_out !== exp) begin $display("FAIL expect=%0d got=%0d", exp, acc_out); errors=errors+1; end
      else $display("PASS expect=%0d got=%0d", exp, acc_out);
    end
  endtask
  initial begin
    @(negedge clk); rst_n=1;
    a=8'sd5;   w_code=2'b01; acc_in=32'sd0;   @(posedge clk); #1; chk(32'sd5);
    a=8'sd5;   w_code=2'b10; acc_in=32'sd7;   @(posedge clk); #1; chk(32'sd2);
    a=8'sd5;   w_code=2'b00; acc_in=32'sd7;   @(posedge clk); #1; chk(32'sd7);
    a=8'sd5;   w_code=2'b11; acc_in=32'sd7;   @(posedge clk); #1; chk(32'sd7);
    a=8'sd100; w_code=2'b10; acc_in=32'sd0;   @(posedge clk); #1; chk(-32'sd100);
    en=0; a=8'sd1; w_code=2'b01; acc_in=32'sd9; @(posedge clk); #1; chk(-32'sd100);
    if (errors==0) $display("SIM_RESULT: ALL_TESTS_PASSED");
    else $display("SIM_RESULT: %0d FAILURES", errors);
    $finish;
  end
endmodule
