cmake_minimum_required(VERSION 3.16)
project(chops_shop_panel LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
include(CTest)
include(GNUInstallDirs)
find_package(PkgConfig REQUIRED)
pkg_check_modules(PANEL_GTK REQUIRED IMPORTED_TARGET gtk4>=4.12)
pkg_check_modules(PANEL_LAYER REQUIRED IMPORTED_TARGET gtk4-layer-shell-0)

# Build the existing wallpaper separately, without changing its target or source.
add_subdirectory(../corner corner)
add_executable(chops-shop-panel main.cpp)
# Layer Shell must precede GTK and Wayland on the link line.
target_link_libraries(chops-shop-panel PRIVATE PkgConfig::PANEL_LAYER PkgConfig::PANEL_GTK)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(chops-shop-panel PRIVATE -Wall -Wextra -Wpedantic)
endif()
install(TARGETS chops-shop-panel RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})

if(BUILD_TESTING)
  add_executable(panel-readings-test tests/readings.cpp)
  target_link_libraries(panel-readings-test PRIVATE PkgConfig::PANEL_GTK)
  add_test(NAME panel-readings COMMAND panel-readings-test)
  set_tests_properties(panel-readings PROPERTIES ENVIRONMENT "GIO_USE_NETWORK_MONITOR=base")
endif()

option(PANEL_COMPOSITOR_TEST "Check panel placement on private labwc outputs" OFF)
if(BUILD_TESTING AND PANEL_COMPOSITOR_TEST)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  add_test(NAME panel-preview COMMAND "${CMAKE_COMMAND}" -E env
    "PATH=$<TARGET_FILE_DIR:chops-shop-panel>:$<TARGET_FILE_DIR:chops-shop-corner>:$ENV{PATH}"
    "${Python3_EXECUTABLE}" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/preview.py"
    --labels "$<TARGET_FILE:panel-readings-test>")
  set_tests_properties(panel-preview PROPERTIES TIMEOUT 120)
endif()
