`timescale 1ns / 1ps

module tb_gate_control_demo;

    // DUT signals
    reg clk;
    reg rst_n;
    reg en;
    reg [7:0] counter;
    reg [7:0] enable;
    reg [7:0] rst;
    wire ready;
    wire [7:0] result;

    // Instantiate DUT
    GateControlDemo dut (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .counter(counter),
        .enable(enable),
        .rst(rst),
        .ready(ready),
        .result(result)
    );

    // Clock generation
    initial clk = 0;
    always #5 clk = ~clk;

    // Test counters
    integer test_count;
    integer pass_count;
    integer fail_count;

    task apply_test;
        input [7:0] tc_counter;
        input [7:0] tc_enable;
        input [7:0] tc_rst;
        input [7:0] texpected;
        begin
            counter = tc_counter;
            enable = tc_enable;
            rst = tc_rst;
            #1;
            test_count = test_count + 1;
            if (result === texpected) begin
                pass_count = pass_count + 1;
                $display("PASS: counter=%0d enable=%0d rst=%0d | result=%0d expected=%0d",
                         tc_counter, tc_enable, tc_rst, result, texpected);
            end else begin
                fail_count = fail_count + 1;
                $display("FAIL: counter=%0d enable=%0d rst=%0d | result=%0d expected=%0d",
                         tc_counter, tc_enable, tc_rst, result, texpected);
            end
        end
    endtask

    initial begin
        test_count = 0;
        pass_count = 0;
        fail_count = 0;

        // Reset
        rst_n = 0;
        en = 0;
        counter = 0;
        enable = 0;
        rst = 0;
        #2;
        rst_n = 1;

        // Test 1: gate_enable passes value when enabled (counter=5, enable=1, rst=0 -> 6)
        apply_test(8'd5, 8'd1, 8'd0, 8'd6);

        // Test 2: counter holds when disabled (counter=5, enable=0, rst=0 -> 5)
        apply_test(8'd5, 8'd0, 8'd0, 8'd5);

        // Test 3: counter resets (counter=200, enable=1, rst=1 -> 0, reset priority)
        apply_test(8'd200, 8'd1, 8'd1, 8'd0);

        // Test 4: gate_enable blocks (counter=42, enable=0, rst=0 -> 42, since reset passes, enable holds)
        apply_test(8'd42, 8'd0, 8'd0, 8'd42);

        // Test 5: LED = MSB of counter after increment (200->201, MSB=1)
        apply_test(8'd200, 8'd1, 8'd0, 8'd201);

        // Test 6: LED = MSB of counter when holding (100->100, MSB=0)
        apply_test(8'd100, 8'd0, 8'd0, 8'd100);

        // Test 7: reset forces 0 regardless of counter
        apply_test(8'd255, 8'd1, 8'd1, 8'd0);

        // Test 8: increment from 255 wraps to 0
        apply_test(8'd255, 8'd1, 8'd0, 8'd0);

        $display("TOTAL: %0d tests, %0d passed, %0d failed", test_count, pass_count, fail_count);
        if (fail_count == 0) begin
            $display("BITEXACT PASS: all %0d tests match golden model", test_count);
        end
        $finish;
    end

endmodule
