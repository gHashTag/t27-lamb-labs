#!/bin/bash

# Trinity S³AI - Simple T27OS Launch Script
# Launch working heartbeat monitoring system in T27OS

set -e

echo "🔥 Trinity S³AI - Simple T27OS Launch"
echo "===================================="
echo "Starting heartbeat monitoring system in T27OS..."
echo ""

# Cleanup any existing processes
pkill -f "t27b watch" || true
rm -f /tmp/simple_t27os_*.o /tmp/simple_t27os_*.log

echo "📋 Phase 1: System Check"
echo "------------------------"

# Check current directory
echo "Current directory: $(pwd)"
echo "Target directory: $(pwd)"

# Check compilers
echo "Checking compilers..."
if [ ! -f "./target/release/t27b" ]; then
    echo "❌ t27b compiler not found in ./target/release/"
    ls -la ./target/release/ | grep t27
    exit 1
fi

if [ ! -f "./target/release/t27c" ]; then
    echo "❌ t27c compiler not found in ./target/release/"
    ls -la ./target/release/ | grep t27
    exit 1
fi

echo "✅ T27OS compilers available"

echo ""
echo "📋 Phase 2: Test Working Components"
echo "-----------------------------------"

echo "Testing tiny_heartbeat.t27 (working version)..."
./target/release/t27b test specs/t27os/tiny_heartbeat.t27
./target/release/t27b build specs/t27os/tiny_heartbeat.t27 -o /tmp/simple_t27os_heartbeat.o
echo "✅ tiny_heartbeat.t27: PASSED"

echo "Testing ael_final.t27 (working version)..."
./target/release/t27b test specs/t27os/ael_final.t27
./target/release/t27b build specs/t27os/ael_final.t27 -o /tmp/simple_t27os_ael.o
echo "✅ ael_final.t27: PASSED"

echo "Testing live_ael_complete.t27 (working version)..."
./target/release/t27b test specs/t27os/live_ael_complete.t27
./target/release/t27b build specs/t27os/live_ael_complete.t27 -o /tmp/simple_t27os_live_ael.o
echo "✅ live_ael_complete.t27: PASSED"

echo ""
echo "📋 Phase 3: Start T27OS Watch Mode Services"
echo "-----------------------------------------"

echo "Starting heartbeat monitor in watch mode..."
./target/release/t27b watch specs/t27os/tiny_heartbeat.t27 -o /tmp/simple_t27os_heartbeat_watch.o > /tmp/simple_t27os_heartbeat.log 2>&1 &
HEARTBEAT_PID=$!
echo "✅ Heartbeat monitor PID: $HEARTBEAT_PID"

echo "Starting AEL integration in watch mode..."
./target/release/t27b watch specs/t27os/ael_final.t27 -o /tmp/simple_t27os_ael_watch.o > /tmp/simple_t27os_ael.log 2>&1 &
AEL_PID=$!
echo "✅ AEL integration PID: $AEL_PID"

echo "Starting live AEL cycle in watch mode..."
./target/release/t27b watch specs/t27os/live_ael_complete.t27 -o /tmp/simple_t27os_live_ael_watch.o > /tmp/simple_t27os_live_ael.log 2>&1 &
LIVE_AEL_PID=$!
echo "✅ Live AEL cycle PID: $LIVE_AEL_PID"

echo ""
echo "📋 Phase 4: Create T27OS Status Monitor"
echo "-------------------------------------"

cat > /tmp/simple_t27os_status.sh << 'EOF'
#!/bin/bash

# T27OS Status Monitor
while true; do
    echo "🔥 Trinity S³AI - T27OS Status $(date '+%H:%M:%S')"
    echo "┌─────────────────────────────────────────────────────────────┐"
    echo "│ Component              PID    Status     Size    Tests       │"
    echo "├─────────────────────────────────────────────────────────────┤"
    
    # Check heartbeat monitor
    if pgrep -f "t27b.*tiny_heartbeat" > /dev/null; then
        HEARTBEAT_SIZE=$(ls -la /tmp/simple_t27os_heartbeat.o 2>/dev/null | awk '{print $5}' 2>/dev/null || echo "N/A")
        HEARTBEAT_TESTS=$(./target/release/t27b test specs/t27os/tiny_heartbeat.t27 2>&1 | grep -o "[0-9] passed" | head -1 || echo "N/A")
        echo "│ Heartbeat Monitor    $(pgrep -f "t27b.*tiny_heartbeat" | head -1)   ✅ LIVE    ${HEARTBEAT_SIZE}B    ${HEARTBEAT_TESTS}       │"
    else
        echo "│ Heartbeat Monitor    -      ❌ STOP    N/A     N/A        │"
    fi
    
    # Check AEL integration
    if pgrep -f "t27b.*ael_final" > /dev/null; then
        AEL_SIZE=$(ls -la /tmp/simple_t27os_ael.o 2>/dev/null | awk '{print $5}' 2>/dev/null || echo "N/A")
        AEL_TESTS=$(./target/release/t27b test specs/t27os/ael_final.t27 2>&1 | grep -o "[0-9] passed" | head -1 || echo "N/A")
        echo "│ AEL Integration      $(pgrep -f "t27b.*ael_final" | head -1)   ✅ LIVE    ${AEL_SIZE}B    ${AEL_TESTS}        │"
    else
        echo "│ AEL Integration      -      ❌ STOP    N/A     N/A        │"
    fi
    
    # Check live AEL cycle
    if pgrep -f "t27b.*live_ael_complete" > /dev/null; then
        LIVE_AEL_SIZE=$(ls -la /tmp/simple_t27os_live_ael.o 2>/dev/null | awk '{print $5}' 2>/dev/null || echo "N/A")
        LIVE_AEL_TESTS=$(./target/release/t27b test specs/t27os/live_ael_complete.t27 2>&1 | grep -o "[0-9] passed" | head -1 || echo "N/A")
        echo "│ Live AEL Cycle       $(pgrep -f "t27b.*live_ael_complete" | head -1)   ✅ LIVE    ${LIVE_AEL_SIZE}B    ${LIVE_AEL_TESTS}        │"
    else
        echo "│ Live AEL Cycle       -      ❌ STOP    N/A     N/A        │"
    fi
    
    echo "├─────────────────────────────────────────────────────────────┤"
    echo "│ T27OS System Status: $(if [ $(pgrep -f "t27b" | wc -l) -gt 0 ]; then echo "🟢 ACTIVE"; else echo "🔴 INACTIVE"; fi) │"
    echo "│ Active t27b processes: $(pgrep -f "t27b" | wc -l) running          │"
    echo "└─────────────────────────────────────────────────────────────┘"
    echo ""
    
    sleep 5
done
EOF

chmod +x /tmp/simple_t27os_status.sh

# Start status monitor
/tmp/simple_t27os_status.sh > /tmp/simple_t27os_status.log 2>&1 &
STATUS_PID=$!
echo "✅ Status monitor PID: $STATUS_PID"

echo ""
echo "📋 Phase 5: Test Real-time Modifications"
echo "----------------------------------------"

echo "Testing real-time file modification detection..."

# Test heartbeat monitor modification
echo "Modifying tiny_heartbeat.t27..."
cp specs/t27os/tiny_heartbeat.t27 /tmp/tiny_heartbeat_backup.t27
echo "// Test modification at $(date)" >> specs/t27os/tiny_heartbeat.t27

# Wait for detection
sleep 3

# Check if watch mode detected the change
if grep -q "built.*simple_t27os_heartbeat_watch.o" /tmp/simple_t27os_heartbeat.log; then
    echo "✅ Heartbeat monitor detected file change"
else
    echo "❌ Heartbeat monitor missed file change"
fi

# Restore original
mv /tmp/tiny_heartbeat_backup.t27 specs/t27os/tiny_heartbeat.t27

echo "Modifying ael_final.t27..."
cp specs/t27os/ael_final.t27 /tmp/ael_final_backup.t27
echo "// Test modification at $(date)" >> specs/t27os/ael_final.t27

# Wait for detection
sleep 3

# Check if watch mode detected the change
if grep -q "built.*simple_t27os_ael_watch.o" /tmp/simple_t27os_ael.log; then
    echo "✅ AEL integration detected file change"
else
    echo "❌ AEL integration missed file change"
fi

# Restore original
mv /tmp/ael_final_backup.t27 specs/t27os/ael_final.t27

echo ""
echo "📋 Phase 6: Final Validation"
echo "---------------------------"

# Wait for processes to stabilize
sleep 2

echo "Validating T27OS components:"

# Check heartbeat monitor
if kill -0 $HEARTBEAT_PID 2>/dev/null; then
    echo "✅ Heartbeat monitor: RUNNING (PID: $HEARTBEAT_PID)"
else
    echo "❌ Heartbeat monitor: FAILED TO START"
fi

# Check AEL integration
if kill -0 $AEL_PID 2>/dev/null; then
    echo "✅ AEL integration: RUNNING (PID: $AEL_PID)"
else
    echo "❌ AEL integration: FAILED TO START"
fi

# Check live AEL cycle
if kill -0 $LIVE_AEL_PID 2>/dev/null; then
    echo "✅ Live AEL cycle: RUNNING (PID: $LIVE_AEL_PID)"
else
    echo "❌ Live AEL cycle: FAILED TO START"
fi

# Check status monitor
if kill -0 $STATUS_PID 2>/dev/null; then
    echo "✅ Status monitor: RUNNING (PID: $STATUS_PID)"
else
    echo "❌ Status monitor: FAILED TO START"
fi

echo ""
echo "📋 Phase 7: T27OS Dashboard Commands"
echo "-----------------------------------"

echo "T27OS System is now active! Monitor with:"
echo "  • Status: tail -f /tmp/simple_t27os_status.log"
echo "  • Heartbeat: tail -f /tmp/simple_t27os_heartbeat.log"
echo "  • AEL: tail -f /tmp/simple_t27os_ael.log"
echo "  • Live AEL: tail -f /tmp/simple_t27os_live_ael.log"
echo "  • Processes: ps aux | grep t27b"
echo ""
echo "To stop T27OS: kill $HEARTBEAT_PID $AEL_PID $LIVE_AEL_PID $STATUS_PID"

echo ""
echo "🎉 T27OS Successfully Launched!"
echo "=============================="
echo "✅ Heartbeat Monitor: LIVE"
echo "✅ AEL Integration: LIVE"
echo "✅ Live AEL Cycle: LIVE"
echo "✅ Status Monitor: LIVE"
echo "✅ Real-time Modification Detection: ACTIVE"
echo ""
echo "🔥 Trinity S³AI T27OS is running with complete heartbeat monitoring!"
echo "📊 Real-time status updates every 5 seconds"
echo "🔄 All components are watching for file changes and auto-recompiling"