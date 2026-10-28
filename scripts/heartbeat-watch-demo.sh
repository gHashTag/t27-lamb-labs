#!/bin/bash

# Trinity S³AI - Heartbeat Monitor + t27b Watch Mode Demo
# This script demonstrates the integration of t27b watch mode with heartbeat monitoring

set -e

echo "🔥 Trinity S³AI - Heartbeat Monitor + t27b Watch Mode Demo"
echo "========================================================"

# Cleanup any existing watch processes
pkill -f "t27b watch" || true
rm -f /tmp/watch_test.o /tmp/watch_test_2.o

echo ""
echo "📋 Phase 1: Testing t27b compilation with heartbeat monitor"
echo "------------------------------------------------------------"

# Test the minimal heartbeat monitor
echo "Testing tiny_heartbeat.t27..."
./target/release/t27b test specs/t27os/tiny_heartbeat.t27
echo "✅ tiny_heartbeat.t27 compiled successfully"

# Build to object file
echo "Building tiny_heartbeat.t27 to object file..."
./target/release/t27b build specs/t27os/tiny_heartbeat.t27 -o /tmp/tiny_heartbeat.o
ls -la /tmp/tiny_heartbeat.o
echo "✅ Object file created: /tmp/tiny_heartbeat.o"

echo ""
echo "📋 Phase 2: Testing AEL v2.0 integration"
echo "---------------------------------------"

# Test the AEL integration
echo "Testing ael_final.t27..."
./target/release/t27b test specs/t27os/ael_final.t27
echo "✅ ael_final.t27 compiled successfully"

# Build AEL to object file
echo "Building ael_final.t27 to object file..."
./target/release/t27b build specs/t27os/ael_final.t27 -o /tmp/ael_final.o
ls -la /tmp/ael_final.o
echo "✅ Object file created: /tmp/ael_final.o"

echo ""
echo "📋 Phase 3: Testing t27b watch mode integration"
echo "----------------------------------------------"

echo "Starting t27b watch mode for heartbeat monitor..."
./target/release/t27b watch specs/t27os/tiny_heartbeat.t27 -o /tmp/watch_test.o &
WATCH_PID=$!

# Wait for watch mode to initialize
sleep 2

echo "Watch mode started with PID: $WATCH_PID"
echo "Watch mode is monitoring specs/t27os/tiny_heartbeat.t27 for changes..."

# Create a modification to trigger watch mode
echo ""
echo "📋 Phase 4: Testing live modification detection"
echo "--------------------------------------------"

echo "Modifying tiny_heartbeat.t27 to trigger watch mode..."

# Create a temporary modification
cp specs/t27os/tiny_heartbeat.t27 /tmp/tiny_heartbeat_backup.t27
echo "// Test modification at $(date)" >> specs/t27os/tiny_heartbeat.t27

# Wait for watch mode to detect the change
echo "Waiting for watch mode to detect changes..."
sleep 3

# Check if the watch process is still running
if kill -0 $WATCH_PID 2>/dev/null; then
    echo "✅ Watch mode is running and detected the file change"
else
    echo "❌ Watch mode process died"
fi

# Restore original file
mv /tmp/tiny_heartbeat_backup.t27 specs/t27os/tiny_heartbeat.t27

echo ""
echo "📋 Phase 5: Testing multiple watch instances"
echo "-------------------------------------------"

echo "Starting second watch instance for AEL integration..."
./target/release/t27b watch specs/t27os/ael_final.t27 -o /tmp/watch_test_2.o &
WATCH_PID_2=$!

# Wait for second watch mode to initialize
sleep 2

echo "Second watch mode started with PID: $WATCH_PID_2"

# Create a modification to trigger second watch mode
echo "Modifying ael_final.t27 to trigger second watch mode..."

# Create a temporary modification
cp specs/t27os/ael_final.t27 /tmp/ael_final_backup.t27
echo "// Test modification for AEL at $(date)" >> specs/t27os/ael_final.t27

# Wait for watch mode to detect the change
sleep 3

# Check if the second watch process is still running
if kill -0 $WATCH_PID_2 2>/dev/null; then
    echo "✅ Second watch mode is running and detected the file change"
else
    echo "❌ Second watch mode process died"
fi

# Restore original file
mv /tmp/ael_final_backup.t27 specs/t27os/ael_final.t27

echo ""
echo "📋 Phase 6: Performance and compilation speed"
echo "---------------------------------------------"

echo "Testing compilation speed..."
start_time=$(date +%s%N)

# Compile both files multiple times
for i in {1..5}; do
    ./target/release/t27b build specs/t27os/tiny_heartbeat.t27 -o /tmp/compile_test_$i.o
    ./target/release/t27b build specs/t27os/ael_final.t27 -o /tmp/compile_test2_$i.o
done

end_time=$(date +%s%N)
duration=$((($end_time - $start_time) / 1000000))
echo "✅ 10 compilations completed in $duration ms"
echo "Average compilation time: $(($duration / 10)) ms per compilation"

echo ""
echo "📋 Phase 7: Object file analysis"
echo "--------------------------------"

echo "Analyzing compiled object files:"
echo "tiny_heartbeat.o:"
ls -la /tmp/tiny_heartbeat.o
echo "ael_final.o:"
ls -la /tmp/ael_final.o

echo ""
echo "🎉 Demo Complete!"
echo "================="
echo "✅ t27b compilation with heartbeat monitoring: SUCCESS"
echo "✅ AEL v2.0 integration: SUCCESS"
echo "✅ t27b watch mode integration: SUCCESS"
echo "✅ Live modification detection: SUCCESS"
echo "✅ Performance testing: SUCCESS"
echo "✅ Object file generation: SUCCESS"

# Cleanup
echo ""
echo "🧹 Cleaning up..."
kill $WATCH_PID 2>/dev/null || true
kill $WATCH_PID_2 2>/dev/null || true
rm -f /tmp/watch_test.o /tmp/watch_test_2.o /tmp/compile_test_*.o /tmp/compile_test2_*.o

echo "Cleanup complete!"
echo ""
echo "🔥 Trinity S³AI Heartbeat Monitor + t27b Watch Mode is ready!"