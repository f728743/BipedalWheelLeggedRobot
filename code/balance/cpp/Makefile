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
