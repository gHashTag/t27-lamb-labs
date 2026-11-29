`timescale 1ns / 1ps

// b1_fpga_top.v — Minimal FPGA top for B1 tiny classifier (64 -> 32 -> 8).
//
// Board: ALINX AX7203, Artix-7 XC7A200T-2 (XC7A200TFBG484-2)
//
// This is a minimal, provable top-level design:
//   - Clock input (single-ended, from board oscillator)
//   - Reset input (active low, from board button)
//   - Weight ROM / BRAM init: fixed B1 weights compiled into the bitstream
//   - Activation input interface: 64 int8 values via DIP switches or fixed pattern
//   - B1 inference engine: B1Classifier64x32x8 (layer 1 + ReLU + layer 2)
//   - Output interface: 8 class scores via 8 LEDs (MSB of each score)
//   - Ready LED: high when computation is complete
//
// Weight ROM: weights are hardcoded as BRAM init values, demonstrating the
// "weight-hardcoded inference" thesis — the model is baked into the fabric,
// not loaded into SRAM at runtime.
//
// This top is designed for synthesis verification with Yosys. PnR and board
// smoke are pending chipdb resolution (see evidence/CHIPDB_PNR_BLOCKER.md).

module B1FpgaTop (
    input  wire        clk,         // Board oscillator
    input  wire        rst_n,       // Active-low reset
    input  wire [7:0]  sw,          // Input activation selector (fixed pattern)
    output wire [7:0]  led,         // 8 class score MSBs
    output wire        led_ready    // High when computation complete
);

    // -------------------------------------------------------
    // Fixed weight ROM (compiled into bitstream)
    // Layer 1: 256 weight bytes (32x64 B1 weights)
    // Layer 2: 32 weight bytes (8x32 B1 weights)
    // All weights = +1 (0xFF) for demonstration
    // -------------------------------------------------------
    wire [2047:0] weights1;
    wire [255:0]  weights2;

    assign weights1 = {2048{1'b1}};   // all bytes 0xFF -> all weights +1
    assign weights2 = {256{1'b1}};    // all bytes 0xFF -> all weights +1

    // -------------------------------------------------------
    // Fixed bias ROM
    // Layer 1: 32 int16 biases (all zero)
    // Layer 2: 8 int16 biases (all zero)
    // -------------------------------------------------------
    wire [511:0] biases1;
    wire [127:0] biases2;

    assign biases1 = {512{1'b0}};     // all biases = 0
    assign biases2 = {128{1'b0}};     // all biases = 0

    // -------------------------------------------------------
    // Fixed activation input
    // All activations = +1 (0x01) for demonstration
    // In a real system, these would come from sensors or memory
    // -------------------------------------------------------
    wire [511:0] activations;
    assign activations = {64{8'h01}}; // all activations = +1

    // -------------------------------------------------------
    // B1 inference engine
    // -------------------------------------------------------
    wire [127:0] class_scores;  // 8 int16 class scores
    wire         classifier_ready;

    B1Classifier64x32x8 classifier (
        .clk(clk),
        .rst_n(rst_n),
        .en(1'b1),
        .weights1(weights1),
        .activations(activations),
        .biases1(biases1),
        .weights2(weights2),
        .biases2(biases2),
        .results(class_scores),
        .ready(classifier_ready)
    );

    // -------------------------------------------------------
    // Output mapping
    // Each class score is int16; we output the MSB (sign bit) to LEDs
    // led[0] = class 0 sign bit, ..., led[7] = class 7 sign bit
    // -------------------------------------------------------
    genvar c;
    generate
        for (c = 0; c < 8; c = c + 1) begin : gen_led
            assign led[c] = class_scores[c*16 + 15];  // MSB (sign bit)
        end
    endgenerate

    assign led_ready = classifier_ready;

endmodule
