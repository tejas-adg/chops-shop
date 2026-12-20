cmake_minimum_required(VERSION 3.16)
project(chops_shop_sky LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(PkgConfig REQUIRED)
pkg_check_modules(CAIRO REQUIRED IMPORTED_TARGET cairo)
pkg_check_modules(GTK REQUIRED IMPORTED_TARGET gtk4 gio-2.0)
pkg_check_modules(GLIB REQUIRED IMPORTED_TARGET glib-2.0)
pkg_check_modules(LAYER REQUIRED IMPORTED_TARGET gtk4-layer-shell-0)

add_library(sky STATIC sky.cpp)
target_link_libraries(sky PUBLIC PkgConfig::CAIRO)
target_include_directories(sky PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  # Keep the sequence of binary64 operations used by the reference.
  target_compile_options(sky PRIVATE -ffp-contract=off)
endif()

pkg_check_modules(WAYLAND REQUIRED IMPORTED_TARGET wayland-client)
pkg_check_modules(PROTOCOLS REQUIRED wayland-protocols)
pkg_get_variable(PROTOCOL_DIR wayland-protocols pkgdatadir)
find_program(SCANNER wayland-scanner)
if(NOT SCANNER)
  message(FATAL_ERROR "Install wayland-scanner for presentation-time bindings")
endif()
set(XML "${PROTOCOL_DIR}/stable/presentation-time/presentation-time.xml")
add_custom_command(OUTPUT presentation-time-client.h presentation-time.c
  COMMAND "${SCANNER}" client-header "${XML}" presentation-time-client.h
  COMMAND "${SCANNER}" private-code "${XML}" presentation-time.c
  DEPENDS "${XML}" VERBATIM)

add_executable(chops-shop-sky main.cpp presentation.cpp presentation-time-client.h presentation-time.c)
target_include_directories(chops-shop-sky PRIVATE ${CMAKE_CURRENT_BINARY_DIR})
# GTK4 Layer Shell must precede GTK and Wayland on the link line.
target_link_libraries(chops-shop-sky PRIVATE PkgConfig::LAYER PkgConfig::GTK PkgConfig::WAYLAND sky)
include(GNUInstallDirs)
install(TARGETS chops-shop-sky RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})

include(CTest)
if(BUILD_TESTING)
  add_executable(sky-tests tests/sky_test.cpp)
  target_link_libraries(sky-tests PRIVATE sky PkgConfig::GLIB)
  add_test(NAME sky-model COMMAND sky-tests)
  add_test(NAME sky-keepsakes COMMAND sky-tests --keepsakes)
  add_test(NAME sky-restart COMMAND ${CMAKE_COMMAND}
           -DAPP=$<TARGET_FILE:chops-shop-sky>
           -DOUT=${CMAKE_CURRENT_BINARY_DIR}/restart
           -P ${CMAKE_CURRENT_SOURCE_DIR}/tests/restart.cmake)
  add_test(NAME sky-worlds COMMAND ${CMAKE_COMMAND}
           -DAPP=$<TARGET_FILE:chops-shop-sky>
           -DOUT=${CMAKE_CURRENT_BINARY_DIR}/worlds
           -P ${CMAKE_CURRENT_SOURCE_DIR}/tests/worlds.cmake)
endif()
