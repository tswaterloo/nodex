cmake_minimum_required(VERSION 3.16)
project(nodex LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

set(NODEX_COMPILE_FLAGS -O3 -Wall -Wextra -Wpedantic)
if(APPLE AND CMAKE_SYSTEM_PROCESSOR MATCHES "arm64")
    # Apple Silicon native tuning
    list(APPEND NODEX_COMPILE_FLAGS -mcpu=apple-m1)
elseif(NOT APPLE)
    list(APPEND NODEX_COMPILE_FLAGS -march=native)
endif()

add_library(nodex_core SHARED
    cpp/src/grid_physics.cpp
    cpp/src/sced_simplex.cpp
    cpp/src/c_api.cpp
)
target_include_directories(nodex_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/cpp/include)
target_compile_options(nodex_core PRIVATE ${NODEX_COMPILE_FLAGS})
