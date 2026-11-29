`timescale 1ns / 1ps

module tb_b1_bridge_demo;

    // DUT signals
    reg clk;
    reg rst_n;
    reg en;
    reg [7:0] w0, w1, w2, w3;
    reg [7:0] a0, a1, a2, a3;
    wire ready;
    wire signed [15:0] result;

    // Instantiate DUT
    B1BridgeDemo dut (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .w0(w0), .w1(w1), .w2(w2), .w3(w3),
        .a0(a0), .a1(a1), .a2(a2), .a3(a3),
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
        input [7:0] tw0, tw1, tw2, tw3;
        input [7:0] ta0, ta1, ta2, ta3;
        input [15:0] texpected;
        begin
            w0 = tw0; w1 = tw1; w2 = tw2; w3 = tw3;
            a0 = ta0; a1 = ta1; a2 = ta2; a3 = ta3;
            en = 1;
            @(posedge clk);
            @(posedge clk);
            test_count = test_count + 1;
            if (result === texpected) begin
                pass_count = pass_count + 1;
                $display("PASS: w0=%0d w1=%0d w2=%0d w3=%0d | a0=%0d a1=%0d a2=%0d a3=%0d | result=%0d expected=%0d",
                         tw0, tw1, tw2, tw3, ta0, ta1, ta2, ta3, result, texpected);
            end else begin
                fail_count = fail_count + 1;
                $display("FAIL: w0=%0d w1=%0d w2=%0d w3=%0d | a0=%0d a1=%0d a2=%0d a3=%0d | result=%0d expected=%0d",
                         tw0, tw1, tw2, tw3, ta0, ta1, ta2, ta3, result, texpected);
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
        w0 = 0; w1 = 0; w2 = 0; w3 = 0;
        a0 = 0; a1 = 0; a2 = 0; a3 = 0;
        @(posedge clk);
        @(posedge clk);
        rst_n = 1;

        // Test 1: w0 bits = +1,-1,+1,-1 ; a = 10,-5,3,-2 ; expected = 10+5+3+2 = 20
        apply_test(8'b00001010, 8'd0, 8'd0, 8'd0, 8'd10, 8'd251, 8'd3, 8'd254, 16'd20);

        // Test 2: all weights +1 ; a = 1,2,3,4 ; expected = 1+2+3+4 = 10
        apply_test(8'b00001111, 8'd0, 8'd0, 8'd0, 8'd1, 8'd2, 8'd3, 8'd4, 16'd10);

        // Test 3: all weights -1 ; a = 1,2,3,4 ; expected = -1-2-3-4 = -10 = 65526
        apply_test(8'b00000000, 8'd0, 8'd0, 8'd0, 8'd1, 8'd2, 8'd3, 8'd4, 16'd65526);

        // Test 4: mixed ; a = 100,200,50,25 ; expected = 100 - 200 + 50 - 25 = -75 = 65461
        apply_test(8'b00001010, 8'd0, 8'd0, 8'd0, 8'd100, 8'd200, 8'd50, 8'd25, 16'd65461);

        $display("TOTAL: %0d tests, %0d passed, %0d failed", test_count, pass_count, fail_count);
        $finish;
    end

endmodule