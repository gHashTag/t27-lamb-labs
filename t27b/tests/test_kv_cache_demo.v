`timescale 1ns / 1ps

module tb_kv_cache_demo;

    // DUT signals
    reg clk;
    reg rst_n;
    reg en;
    // Q
    reg [7:0] q0, q1, q2, q3;
    // K cache (4 positions x 4 dims)
    reg [7:0] k0_0, k0_1, k0_2, k0_3;
    reg [7:0] k1_0, k1_1, k1_2, k1_3;
    reg [7:0] k2_0, k2_1, k2_2, k2_3;
    reg [7:0] k3_0, k3_1, k3_2, k3_3;
    // V cache (4 positions x 4 dims)
    reg [7:0] v0_0, v0_1, v0_2, v0_3;
    reg [7:0] v1_0, v1_1, v1_2, v1_3;
    reg [7:0] v2_0, v2_1, v2_2, v2_3;
    reg [7:0] v3_0, v3_1, v3_2, v3_3;
    // Channel
    reg [7:0] channel;
    wire ready;
    wire signed [15:0] result;

    // Instantiate DUT
    KvCacheDemo4x4 dut (
        .clk(clk), .rst_n(rst_n), .en(en),
        .q0(q0), .q1(q1), .q2(q2), .q3(q3),
        .k0_0(k0_0), .k0_1(k0_1), .k0_2(k0_2), .k0_3(k0_3),
        .k1_0(k1_0), .k1_1(k1_1), .k1_2(k1_2), .k1_3(k1_3),
        .k2_0(k2_0), .k2_1(k2_1), .k2_2(k2_2), .k2_3(k2_3),
        .k3_0(k3_0), .k3_1(k3_1), .k3_2(k3_2), .k3_3(k3_3),
        .v0_0(v0_0), .v0_1(v0_1), .v0_2(v0_2), .v0_3(v0_3),
        .v1_0(v1_0), .v1_1(v1_1), .v1_2(v1_2), .v1_3(v1_3),
        .v2_0(v2_0), .v2_1(v2_1), .v2_2(v2_2), .v2_3(v2_3),
        .v3_0(v3_0), .v3_1(v3_1), .v3_2(v3_2), .v3_3(v3_3),
        .channel(channel),
        .ready(ready), .result(result)
    );

    // Clock generation
    initial clk = 0;
    always #5 clk = ~clk;

    // Test counters
    integer test_count;
    integer pass_count;
    integer fail_count;

    initial begin
        test_count = 0;
        pass_count = 0;
        fail_count = 0;

        // Reset
        rst_n = 0;
        en = 0;
        q0 = 0; q1 = 0; q2 = 0; q3 = 0;
        k0_0 = 0; k0_1 = 0; k0_2 = 0; k0_3 = 0;
        k1_0 = 0; k1_1 = 0; k1_2 = 0; k1_3 = 0;
        k2_0 = 0; k2_1 = 0; k2_2 = 0; k2_3 = 0;
        k3_0 = 0; k3_1 = 0; k3_2 = 0; k3_3 = 0;
        v0_0 = 0; v0_1 = 0; v0_2 = 0; v0_3 = 0;
        v1_0 = 0; v1_1 = 0; v1_2 = 0; v1_3 = 0;
        v2_0 = 0; v2_1 = 0; v2_2 = 0; v2_3 = 0;
        v3_0 = 0; v3_1 = 0; v3_2 = 0; v3_3 = 0;
        channel = 0;
        #2;
        rst_n = 1;

        // Helper macro-like: set all signals then check
        // Test 1: Q=[1,0,0,0], K0=[1,0,0,0] wins -> V0[0]=42, channel 0
        q0 = 8'd1; q1 = 8'd0; q2 = 8'd0; q3 = 8'd0;
        k0_0 = 8'd1; k0_1 = 8'd0; k0_2 = 8'd0; k0_3 = 8'd0;
        k1_0 = 8'd0; k1_1 = 8'd0; k1_2 = 8'd0; k1_3 = 8'd0;
        k2_0 = 8'd0; k2_1 = 8'd0; k2_2 = 8'd0; k2_3 = 8'd0;
        k3_0 = 8'd0; k3_1 = 8'd0; k3_2 = 8'd0; k3_3 = 8'd0;
        v0_0 = 8'd42; v0_1 = 8'd0; v0_2 = 8'd0; v0_3 = 8'd0;
        v1_0 = 8'd0; v1_1 = 8'd0; v1_2 = 8'd0; v1_3 = 8'd0;
        v2_0 = 8'd0; v2_1 = 8'd0; v2_2 = 8'd0; v2_3 = 8'd0;
        v3_0 = 8'd0; v3_1 = 8'd0; v3_2 = 8'd0; v3_3 = 8'd0;
        channel = 8'd0;
        en = 1;
        #1;
        test_count = test_count + 1;
        if (result === 16'sd42) begin
            pass_count = pass_count + 1;
            $display("PASS test1: result=%0d expected=42", result);
        end else begin
            fail_count = fail_count + 1;
            $display("FAIL test1: result=%0d expected=42", result);
        end

        // Test 2: Q=[1,1,1,1], K0=[1,1,1,1] score=4 wins -> V0[0]=100
        q0 = 8'd1; q1 = 8'd1; q2 = 8'd1; q3 = 8'd1;
        k0_0 = 8'd1; k0_1 = 8'd1; k0_2 = 8'd1; k0_3 = 8'd1;
        k1_0 = 8'd0; k1_1 = 8'd0; k1_2 = 8'd0; k1_3 = 8'd0;
        k2_0 = 8'd0; k2_1 = 8'd0; k2_2 = 8'd0; k2_3 = 8'd0;
        k3_0 = 8'd0; k3_1 = 8'd0; k3_2 = 8'd0; k3_3 = 8'd0;
        v0_0 = 8'd100; v0_1 = 8'd0; v0_2 = 8'd0; v0_3 = 8'd0;
        v1_0 = 8'd0; v1_1 = 8'd0; v1_2 = 8'd0; v1_3 = 8'd0;
        v2_0 = 8'd0; v2_1 = 8'd0; v2_2 = 8'd0; v2_3 = 8'd0;
        v3_0 = 8'd0; v3_1 = 8'd0; v3_2 = 8'd0; v3_3 = 8'd0;
        channel = 8'd0;
        #1;
        test_count = test_count + 1;
        if (result === 16'sd100) begin
            pass_count = pass_count + 1;
            $display("PASS test2: result=%0d expected=100", result);
        end else begin
            fail_count = fail_count + 1;
            $display("FAIL test2: result=%0d expected=100", result);
        end

        // Test 3: Q=[1,0,0,0], K3=[1,0,0,0] wins -> V3[0]=99
        q0 = 8'd1; q1 = 8'd0; q2 = 8'd0; q3 = 8'd0;
        k0_0 = 8'd0; k0_1 = 8'd0; k0_2 = 8'd0; k0_3 = 8'd0;
        k1_0 = 8'd0; k1_1 = 8'd0; k1_2 = 8'd0; k1_3 = 8'd0;
        k2_0 = 8'd0; k2_1 = 8'd0; k2_2 = 8'd0; k2_3 = 8'd0;
        k3_0 = 8'd1; k3_1 = 8'd0; k3_2 = 8'd0; k3_3 = 8'd0;
        v0_0 = 8'd0; v0_1 = 8'd0; v0_2 = 8'd0; v0_3 = 8'd0;
        v1_0 = 8'd0; v1_1 = 8'd0; v1_2 = 8'd0; v1_3 = 8'd0;
        v2_0 = 8'd0; v2_1 = 8'd0; v2_2 = 8'd0; v2_3 = 8'd0;
        v3_0 = 8'd99; v3_1 = 8'd0; v3_2 = 8'd0; v3_3 = 8'd0;
        channel = 8'd0;
        #1;
        test_count = test_count + 1;
        if (result === 16'sd99) begin
            pass_count = pass_count + 1;
            $display("PASS test3: result=%0d expected=99", result);
        end else begin
            fail_count = fail_count + 1;
            $display("FAIL test3: result=%0d expected=99", result);
        end

        // Test 4: All K=0, scores=0 -> argmax=0 -> V0[0]=7
        q0 = 8'd0; q1 = 8'd0; q2 = 8'd0; q3 = 8'd0;
        k0_0 = 8'd0; k0_1 = 8'd0; k0_2 = 8'd0; k0_3 = 8'd0;
        k1_0 = 8'd0; k1_1 = 8'd0; k1_2 = 8'd0; k1_3 = 8'd0;
        k2_0 = 8'd0; k2_1 = 8'd0; k2_2 = 8'd0; k2_3 = 8'd0;
        k3_0 = 8'd0; k3_1 = 8'd0; k3_2 = 8'd0; k3_3 = 8'd0;
        v0_0 = 8'd7; v0_1 = 8'd0; v0_2 = 8'd0; v0_3 = 8'd0;
        v1_0 = 8'd0; v1_1 = 8'd0; v1_2 = 8'd0; v1_3 = 8'd0;
        v2_0 = 8'd0; v2_1 = 8'd0; v2_2 = 8'd0; v2_3 = 8'd0;
        v3_0 = 8'd0; v3_1 = 8'd0; v3_2 = 8'd0; v3_3 = 8'd0;
        channel = 8'd0;
        #1;
        test_count = test_count + 1;
        if (result === 16'sd7) begin
            pass_count = pass_count + 1;
            $display("PASS test4: result=%0d expected=7", result);
        end else begin
            fail_count = fail_count + 1;
            $display("FAIL test4: result=%0d expected=7", result);
        end

        // Test 5: Channel select -> V0[2]=88
        q0 = 8'd1; q1 = 8'd0; q2 = 8'd0; q3 = 8'd0;
        k0_0 = 8'd1; k0_1 = 8'd0; k0_2 = 8'd0; k0_3 = 8'd0;
        k1_0 = 8'd0; k1_1 = 8'd0; k1_2 = 8'd0; k1_3 = 8'd0;
        k2_0 = 8'd0; k2_1 = 8'd0; k2_2 = 8'd0; k2_3 = 8'd0;
        k3_0 = 8'd0; k3_1 = 8'd0; k3_2 = 8'd0; k3_3 = 8'd0;
        v0_0 = 8'd10; v0_1 = 8'd20; v0_2 = 8'd88; v0_3 = 8'd40;
        v1_0 = 8'd0; v1_1 = 8'd0; v1_2 = 8'd0; v1_3 = 8'd0;
        v2_0 = 8'd0; v2_1 = 8'd0; v2_2 = 8'd0; v2_3 = 8'd0;
        v3_0 = 8'd0; v3_1 = 8'd0; v3_2 = 8'd0; v3_3 = 8'd0;
        channel = 8'd2;
        #1;
        test_count = test_count + 1;
        if (result === 16'sd88) begin
            pass_count = pass_count + 1;
            $display("PASS test5: result=%0d expected=88", result);
        end else begin
            fail_count = fail_count + 1;
            $display("FAIL test5: result=%0d expected=88", result);
        end

        // Test 6: Negative V -> V0[0]=-50
        q0 = 8'd255; q1 = 8'd255; q2 = 8'd255; q3 = 8'd255;
        k0_0 = 8'd255; k0_1 = 8'd255; k0_2 = 8'd255; k0_3 = 8'd255;
        k1_0 = 8'd0; k1_1 = 8'd0; k1_2 = 8'd0; k1_3 = 8'd0;
        k2_0 = 8'd0; k2_1 = 8'd0; k2_2 = 8'd0; k2_3 = 8'd0;
        k3_0 = 8'd0; k3_1 = 8'd0; k3_2 = 8'd0; k3_3 = 8'd0;
        v0_0 = 8'd206; v0_1 = 8'd0; v0_2 = 8'd0; v0_3 = 8'd0; // -50 as u8
        v1_0 = 8'd0; v1_1 = 8'd0; v1_2 = 8'd0; v1_3 = 8'd0;
        v2_0 = 8'd0; v2_1 = 8'd0; v2_2 = 8'd0; v2_3 = 8'd0;
        v3_0 = 8'd0; v3_1 = 8'd0; v3_2 = 8'd0; v3_3 = 8'd0;
        channel = 8'd0;
        #1;
        test_count = test_count + 1;
        if (result === -16'sd50) begin
            pass_count = pass_count + 1;
            $display("PASS test6: result=%0d expected=-50", result);
        end else begin
            fail_count = fail_count + 1;
            $display("FAIL test6: result=%0d expected=-50", result);
        end

        // Test 7: Q=[1,0,0,0], K2=[2,0,0,0] score=2 wins -> V2[0]=-30
        q0 = 8'd1; q1 = 8'd0; q2 = 8'd0; q3 = 8'd0;
        k0_0 = 8'd0; k0_1 = 8'd0; k0_2 = 8'd0; k0_3 = 8'd0;
        k1_0 = 8'd0; k1_1 = 8'd0; k1_2 = 8'd0; k1_3 = 8'd0;
        k2_0 = 8'd2; k2_1 = 8'd0; k2_2 = 8'd0; k2_3 = 8'd0;
        k3_0 = 8'd0; k3_1 = 8'd0; k3_2 = 8'd0; k3_3 = 8'd0;
        v0_0 = 8'd0; v0_1 = 8'd0; v0_2 = 8'd0; v0_3 = 8'd0;
        v1_0 = 8'd0; v1_1 = 8'd0; v1_2 = 8'd0; v1_3 = 8'd0;
        v2_0 = 8'd226; v2_1 = 8'd0; v2_2 = 8'd0; v2_3 = 8'd0; // -30 as u8
        v3_0 = 8'd0; v3_1 = 8'd0; v3_2 = 8'd0; v3_3 = 8'd0;
        channel = 8'd0;
        #1;
        test_count = test_count + 1;
        if (result === -16'sd30) begin
            pass_count = pass_count + 1;
            $display("PASS test7: result=%0d expected=-30", result);
        end else begin
            fail_count = fail_count + 1;
            $display("FAIL test7: result=%0d expected=-30", result);
        end

        $display("TOTAL: %0d tests, %0d passed, %0d failed", test_count, pass_count, fail_count);
        if (fail_count == 0) begin
            $display("BITEXACT PASS: all %0d tests match golden model", test_count);
        end
        $finish;
    end

endmodule
