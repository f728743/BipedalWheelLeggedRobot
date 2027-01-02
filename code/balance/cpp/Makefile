CXXFLAGS = -std=c++11 -O2 -Wall -Wextra -Werror -ffp-contract=off -fno-fast-math -fno-exceptions -fno-rtti
XTENSA ?= $(HOME)/.platformio/packages/toolchain-xtensa-esp-elf/bin/xtensa-esp32s3-elf-g++
all: build/force.so build/force-s3.o

build/force.so: force.cpp force.hpp models.inc bridge.cpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -fPIC -shared force.cpp bridge.cpp -o $@

build/force-s3.o: force.cpp force.hpp models.inc
	mkdir -p build
	$(XTENSA) $(CXXFLAGS) -c force.cpp -o $@

build/response.so: force.cpp force.hpp models.inc response.cpp response.hpp tilt.hpp guard.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -fPIC -shared force.cpp response.cpp -o $@

.PHONY: check-cycle
check-cycle: build/check-cycle
	./build/check-cycle

build/check-cycle: force.cpp force.hpp models.inc check_cycle.cpp cycle.hpp cycle_test.hpp tilt.hpp guard.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) force.cpp check_cycle.cpp -o $@

build/synthetic: ../telemetry/synthetic.cpp can_events.hpp recorder.hpp cycle.hpp tilt.hpp guard.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -I. $< -lz -o $@

.PHONY: check-telemetry
check-telemetry: check-cycle build/synthetic build/check-probe build/synthetic-pulses build/synthetic-compare build/check-offline
	./build/check-offline
	./build/check-probe
	python3 -B ../telemetry/test_telemetry.py
	python3 -B ../telemetry/test_pulses.py
	python3 -B ../telemetry/test_compare.py

build/check-probe: check_probe.cpp wheel_probe.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) check_probe.cpp -o $@

build/synthetic-pulses: ../telemetry/synthetic_pulses.cpp pulse_log.hpp can_events.hpp recorder.hpp cycle.hpp tilt.hpp guard.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -I. $< -lz -o $@

build/synthetic-compare: ../telemetry/synthetic_compare.cpp imu_compare.hpp pulse_log.hpp recorder.hpp cycle.hpp tilt.hpp guard.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -I. $< -lz -o $@

build/check-offline: check_offline.cpp offline_log.hpp imu_compare.hpp pulse_log.hpp recorder.hpp cycle.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -lz -o $@
